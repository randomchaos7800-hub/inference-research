#!/bin/bash
set -euo pipefail
BASE=~/models/muse-glimmer15
LOG=$BASE/logs
BIN=~/llama.cpp-muse/build/bin
WT=~/models/cascade3/wt/wikitext-2-raw/wiki.test.raw
N="nice -n 15 ionice -c3"
T=6
ts(){ date +%s; }

echo "$(date -Is) START BF16 base logits (40 chunks x 512)" | tee -a $LOG/kld-pipeline.log
s=$(ts)
$N $BIN/llama-perplexity -m $BASE/gguf/Muse-Glimmer-1.5-30B-BF16.gguf \
  -f $WT -c 512 --chunks 40 -ngl 0 -t $T \
  --kl-divergence-base $BASE/base40.kld > $LOG/kld-base-bf16.log 2>&1
e=$(ts); echo $((e - s)) > $LOG/kld-base-bf16.secs
echo "$(date -Is) DONE BF16 base logits in $((e - s))s" | tee -a $LOG/kld-pipeline.log

for pair in \
  "meta-INT4-Q4_K:$BASE/official/Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf" \
  "unsloth-UD-Q4_K_XL:$BASE/official/Muse-Glimmer-1.5-30B-UD-Q4_K_XL.gguf" \
  "our-Q4_K_M:$BASE/gguf/Muse-Glimmer-1.5-30B-Q4_K_M.gguf" \
  "our-v2-Q8attn-IQ4NL:$BASE/gguf/Muse-Glimmer-1.5-30B-v2-Q8attn-IQ4NL.gguf"; do
  name="${pair%%:*}"
  path="${pair#*:}"
  echo "$(date -Is) START KLD $name" | tee -a $LOG/kld-pipeline.log
  s=$(ts)
  $N $BIN/llama-perplexity -m "$path" \
    -f $WT -c 512 --chunks 40 -ngl 0 -t $T \
    --kl-divergence-base $BASE/base40.kld --kl-divergence > "$LOG/kld-$name.log" 2>&1
  e=$(ts); echo $((e - s)) > "$LOG/kld-$name.secs"
  echo "$(date -Is) DONE KLD $name in $((e - s))s" | tee -a $LOG/kld-pipeline.log
done

date -Is > $LOG/kld-pipeline.done
echo "$(date -Is) KLD_PIPELINE_COMPLETE" | tee -a $LOG/kld-pipeline.log
