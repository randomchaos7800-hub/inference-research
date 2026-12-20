#!/bin/bash
set -euo pipefail
BASE=~/models/muse-glimmer15
LOG=$BASE/logs
WT=~/models/cascade3/wt/wikitext-2-raw/wiki.test.raw
NS=~/work/museq/harness/bench/llama-server-ns
ts(){ date +%s; }

for pair in \
  "meta-INT4-Q4_K:$BASE/official/Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf" \
  "unsloth-UD-Q4_K_XL:$BASE/official/Muse-Glimmer-1.5-30B-UD-Q4_K_XL.gguf" \
  "our-Q4_K_M:$BASE/gguf/Muse-Glimmer-1.5-30B-Q4_K_M.gguf" \
  "our-v2-Q8attn-IQ4NL:$BASE/gguf/Muse-Glimmer-1.5-30B-v2-Q8attn-IQ4NL.gguf"; do
  name="${pair%%:*}"
  path="${pair#*:}"
  echo "$(date -Is) START GPU KLD $name" | tee -a $LOG/kld-gpu.log
  s=$(ts)
  LLAMA_BIN=llama-perplexity $NS -m "$path" \
    -f $WT -c 512 --chunks 40 -ngl 99 -fa on -t 7 -ts 1,1 \
    --kl-divergence-base $BASE/base40.kld --kl-divergence > "$LOG/kld-gpu-$name.log" 2>&1
  e=$(ts); echo $((e - s)) > "$LOG/kld-gpu-$name.secs"
  echo "$(date -Is) DONE GPU KLD $name in $((e - s))s" | tee -a $LOG/kld-gpu.log
  grep -E "Mean PPL\(Q\)|Mean KLD|99\.0%.*KLD|Median  KLD|Same top p|Mean PPL\(Q\)/PPL\(base\)" "$LOG/kld-gpu-$name.log" | tee -a $LOG/kld-gpu.log
done
echo "$(date -Is) KLD_GPU_COMPLETE" | tee -a $LOG/kld-gpu.log
