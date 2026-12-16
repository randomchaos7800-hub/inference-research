#!/bin/bash
# runs INSIDE the namespace launcher as uid 1000
export HOME=/home/dino
set -u
R=$HOME/engines/inkling2-pascal; M=$HOME/models/inkling2-mini
Q=$M/Inkling-2-Mini-Pascal-GP104-Q4_1.gguf; D=$M/dspark-Inkling-2-Mini-Z420-Q8_0.gguf
O=$HOME/engines/inkling2-results; mkdir -p $O
TOK=200002,200004,34182,279,154554,150628,25,220,15,200010,200000,200004,3711,149878,154603,152743,153938,149879,149916,198906,52,155682,150151,149878,197696,386,160174,150299,149880,156518,150874,149899,150055,11,151029,11,149979,7,16,8,160219,11,156469,78497,11,149880,150819,152408,13,200010,200001,200004
nvidia-smi --query-gpu=index,name,pci.bus_id,memory.total,driver_version --format=csv
nvidia-smi topo -m 2>&1 | head -6
( while true; do nvidia-smi --query-gpu=timestamp,index,clocks.gr,clocks.mem,memory.used,power.draw,temperature.gpu,utilization.gpu --format=csv,noheader; sleep 2; done ) > $O/smi.csv 2>&1 &
SMI=$!
run() { local name=$1; shift; echo "===== $name: $*"; timeout 900 "$@" > $O/$name.log 2>&1; echo "rc=$?"; grep -E "transport|ring|VRAM|vram|residen|run [0-9]+/|MEDIAN|loaded|locked|pp=|tg=|dspark_acc|error|Error|FAIL|free" $O/$name.log | head -40; }
cd $R
run unit2 timeout 600 bin/unit_tests
run A_author_cmd bin/ink_run --model $Q --gen 128 --runs 5 --tokens $TOK --max-ctx 32768 --kv8 --dspark $D --gpu-reserve 512 --dump-tokens $O/A.tok
run B_speedv2_64k bin/ink_run --model $Q --gen 128 --runs 5 --tokens $TOK --max-ctx 65536 --kv8 --dspark $D --p-cum 0.45 --min-drafts 1 --dump-tokens $O/B.tok
run C_nodspark bin/ink_run --model $Q --gen 128 --runs 5 --tokens $TOK --max-ctx 65536 --kv8 --dump-tokens $O/C.tok
run D_host_uva bin/ink_run --model $Q --gen 128 --runs 5 --tokens $TOK --max-ctx 65536 --kv8 --dspark $D --p-cum 0.45 --min-drafts 1 --p2p host --dump-tokens $O/D.tok
run E_pp512 bin/ink_run --model $Q --gen 32 --runs 3 --bench-pp 512 --max-ctx 32768 --kv8
run F_gen512 bin/ink_run --model $Q --gen 512 --runs 3 --tokens $TOK --max-ctx 65536 --kv8 --dspark $D --p-cum 0.45 --min-drafts 1 --dump-tokens $O/F.tok
run G_1card_expertram env CUDA_VISIBLE_DEVICES=0 ncard1/bin/ink_run --model $Q --gen 128 --runs 3 --tokens $TOK --max-ctx 16384 --kv8 --dspark $D --p-cum 0.45 --min-drafts 1 --expert-ram-gib 6 --dump-tokens $O/G.tok
kill $SMI
echo "===== token parity"; for x in A B C D F G; do echo "$x: $(head -c 300 $O/$x.tok 2>/dev/null)"; done
