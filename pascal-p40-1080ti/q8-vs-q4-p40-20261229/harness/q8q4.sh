#!/bin/bash
# Q8_0 against Q4_K_M of the same model on the P40, llama.cpp. Speed first (Q4 Q8 Q8 Q4 per model), then perplexity. Start only through start.sh, which holds the time limit and brings the 95B back.
D=$HOME/models/q8q4-pascal; W=$HOME/work/nemotron120; Q=$HOME/work/q8q4; export LL=$HOME/llama.cpp-p40/build CTX=32768 NREP=128; T0=$(date +%s); LIM=1370
el(){ echo $(( $(date +%s)-T0 )); }
[ $(grep -c "^OK " $D/dl.log) = 4 ] || { echo "downloads not verified"; exit 1; }
[[ "$(head -1 ~/GPU_OWNER)" == "serving qwen4"* ]] || { echo "bench is taken: $(cat ~/GPU_OWNER)"; exit 1; }
~/bin/bench-big off || exit 1; sleep 3; : > $Q/runs.txt; O=$Q/ppl-$(date +%Y%m%d-%H%M); mkdir -p $O; echo "$O" > $Q/ppl.txt
r(){ [ $(el) -gt $((LIM-240)) ] && { echo "SKIP $1, time $(el)s"; return; }; echo "== $1 at $(el)s"
  M=$D/$2 VER=$1 ANS=$3 bash $W/run_ll.sh 2>&1 | grep -E "rc=|HOT|LIMIT|LOWMEM|owner:|busy|SKIP|locked"; o=$(ls -dt $W/runs/$1-* | head -1); grep -E "ANSWER|median|PROMPT|ERROR|READY" $o/ll.log | cut -c1-140; echo "$o" >> $Q/runs.txt; }
p(){ n=$1 f=$2; shift 2; left=$((LIM-$(el))); [ $left -lt 45 ] && { echo "SKIP ppl $n, time $(el)s"; return; }; echo "== ppl $n at $(el)s"
  bash $Q/ppl.sh 1 0000:0b:00.0 $D/$f 60 $O/$n.log $((left<150?left:150)) --save-all-logits $Q/base.kld "$@"; echo "rc=$?"; grep -E "Final|Mean PPL\(Q\) |Mean    KLD|Same top|HOT|error" $O/$n.log | cut -c1-140; }
A4=qwen3-8b-PF-Q4_K_M.gguf A8=qwen3-8b-PF-Q8_0.gguf B4=gemma4_12b-pascal-Q4_K_M.gguf B8=gemma4_12b-pascal_q8_0.gguf
r q3-8b-q4-a $A4 1; r q3-8b-q8-a $A8 1; r q3-8b-q8-b $A8 0; r q3-8b-q4-b $A4 0
r gem12b-q4-a $B4 1; r gem12b-q8-a $B8 1; r gem12b-q8-b $B8 0; r gem12b-q4-b $B4 0
exec 9>$HOME/engines/gpu1.flock; flock -n 9 || { echo "card locked, no perplexity"; exit 1; }
echo "0b:00.0: home3 perplexity $(date -Is)" >> ~/GPU_OWNER
p q3-8b-q8 $A8; [ -s base.kld ] && p q3-8b-q4 $A4 --kl-divergence; rm -f base.kld
p gem12b-q8 $B8; [ -s base.kld ] && p gem12b-q4 $B4 --kl-divergence; rm -f base.kld
echo "ALL_DONE at $(el)s"
