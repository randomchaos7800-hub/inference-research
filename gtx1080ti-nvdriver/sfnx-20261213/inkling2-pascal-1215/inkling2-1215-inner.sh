#!/bin/bash
# runs INSIDE the namespace launcher as uid 1000 — 12-15 retest of babf3fb (clean clone)
set -u
R=/home/dino/engines/inkling2-pascal-1215; M=/home/dino/models/inkling2-mini
Q=$M/Inkling-2-Mini-Pascal-GP104-Q4_1.gguf; D=$M/dspark-Inkling-2-Mini-Z420-Q8_0.gguf
O=/home/dino/engines/inkling2-results-1215; mkdir -p $O
TOK=200002,200004,34182,279,154554,150628,25,220,15,200010,200000,200004,3711,149878,154603,152743,153938,149879,149916,198906,52,155682,150151,149878,197696,386,160174,150299,149880,156518,150874,149899,150055,11,151029,11,149979,7,16,8,160219,11,156469,78497,11,149880,150819,152408,13,200010,200001,200004
SV="--max-ctx 65536 --kv8 --dspark $D --p-cum 0.45 --min-drafts 1"
nvidia-smi --query-gpu=index,name,pci.bus_id,memory.total,driver_version --format=csv
( while true; do nvidia-smi --query-gpu=timestamp,index,clocks.gr,clocks.mem,memory.used,power.draw,temperature.gpu,utilization.gpu --format=csv,noheader; sleep 1; done ) > $O/smi.csv 2>&1 &
SMI=$!
run() { local name=$1; shift; echo "===== $(date +%T) $name"; timeout 900 "$@" > $O/$name.log 2>&1; echo "rc=$?"; grep -E "transport|VRAM used|residen|MEDIAN|error|Error|FAIL|SUMMARY" $O/$name.log | head -12; }
cd $R
run unit2 timeout 600 bin/unit_tests
# --- identical to 12-14 suite ---
run A_author_cmd bin/ink_run --model $Q --gen 128 --runs 5 --tokens $TOK --max-ctx 32768 --kv8 --dspark $D --gpu-reserve 512 --dump-tokens $O/A.tok
run B_speedv2_64k bin/ink_run --model $Q --gen 128 --runs 5 --tokens $TOK $SV --dump-tokens $O/B.tok
run C_nodspark bin/ink_run --model $Q --gen 128 --runs 5 --tokens $TOK --max-ctx 65536 --kv8 --dump-tokens $O/C.tok
run D_host_uva bin/ink_run --model $Q --gen 128 --runs 5 --tokens $TOK $SV --p2p host --dump-tokens $O/D.tok
run E_pp512 bin/ink_run --model $Q --gen 32 --runs 3 --bench-pp 512 --max-ctx 32768 --kv8
run F_gen512 bin/ink_run --model $Q --gen 512 --runs 3 --tokens $TOK $SV --dump-tokens $O/F.tok
run G_1card_expertram env CUDA_VISIBLE_DEVICES=0 ncard1/bin/ink_run --model $Q --gen 128 --runs 3 --tokens $TOK --max-ctx 16384 --kv8 --dspark $D --p-cum 0.45 --min-drafts 1 --expert-ram-gib 6 --dump-tokens $O/G.tok
# --- new for 12-15 ---
run H_pp2048 bin/ink_run --model $Q --gen 32 --runs 2 --bench-pp 2048 --max-ctx 65536 --kv8
run I_pp8192 bin/ink_run --model $Q --gen 32 --runs 2 --bench-pp 8192 --max-ctx 65536 --kv8
for q in q_fact q_math q_sql; do
  run J_$q bin/ink_run --model $Q --gen 200 --runs 2 --tokens $(cat $O/$q.ids) $SV --dump-tokens $O/$q.tok
  run K_${q}_nods bin/ink_run --model $Q --gen 200 --runs 1 --tokens $(cat $O/$q.ids) --max-ctx 65536 --kv8 --dump-tokens $O/${q}_nods.tok
done
run L_long3k bin/ink_run --model $Q --gen 256 --runs 2 --tokens $(cat $O/q_long.ids) $SV --dump-tokens $O/q_long.tok
run M_1card_fact env CUDA_VISIBLE_DEVICES=0 ncard1/bin/ink_run --model $Q --gen 200 --runs 1 --tokens $(cat $O/q_fact.ids) --max-ctx 16384 --kv8 --dspark $D --p-cum 0.45 --min-drafts 1 --expert-ram-gib 6 --dump-tokens $O/q_fact_1card.tok
kill $SMI
echo "===== $(date +%T) INNER DONE"
