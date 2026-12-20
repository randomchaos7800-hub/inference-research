#!/bin/bash
set -euo pipefail
BASE=~/models/muse-glimmer15
LOG=$BASE/logs
BIN=~/llama.cpp-muse/build/bin
N="nice -n 15 ionice -c3"

echo "$(date -Is) Converting HF BF16 to GGUF..." | tee -a $LOG/stage1b.log
t0=$(date +%s)
$N $BASE/venv/bin/python ~/llama.cpp-muse/convert_hf_to_gguf.py \
  $BASE/hf --outtype bf16 --outfile $BASE/gguf/Muse-Glimmer-1.5-30B-BF16.gguf \
  > $LOG/convert-bf16.log 2>&1
t1=$(date +%s)
echo $((t1 - t0)) > $LOG/convert-bf16.secs
echo "$(date -Is) BF16 conversion finished in $((t1 - t0))s." | tee -a $LOG/stage1b.log
sha256sum $BASE/gguf/Muse-Glimmer-1.5-30B-BF16.gguf | tee $LOG/bf16-sha256.txt

echo "$(date -Is) Dry-run + quantize plain Q4_K_M..." | tee -a $LOG/stage1b.log
$BIN/llama-quantize --dry-run \
  $BASE/gguf/Muse-Glimmer-1.5-30B-BF16.gguf $BASE/gguf/Muse-Glimmer-1.5-30B-Q4_K_M.gguf Q4_K_M 6 \
  > $LOG/quant-q4km-dryrun.log 2>&1
t0=$(date +%s)
$N $BIN/llama-quantize \
  $BASE/gguf/Muse-Glimmer-1.5-30B-BF16.gguf $BASE/gguf/Muse-Glimmer-1.5-30B-Q4_K_M.gguf Q4_K_M 6 \
  > $LOG/quant-q4km.log 2>&1
t1=$(date +%s)
echo $((t1 - t0)) > $LOG/quant-q4km.secs
echo "$(date -Is) Q4_K_M quantize finished in $((t1 - t0))s." | tee -a $LOG/stage1b.log
sha256sum $BASE/gguf/Muse-Glimmer-1.5-30B-Q4_K_M.gguf | tee $LOG/q4km-sha256.txt

echo "$(date -Is) Dry-run + quantize custom mix (q8_0 attn/embd/out + iq4_nl ffn)..." | tee -a $LOG/stage1b.log
TT="--token-embedding-type q8_0 --output-tensor-type q8_0 --tensor-type attn_(q|k|v|output|gate)=q8_0 --tensor-type ffn_(gate|up|down)=iq4_nl"
$BIN/llama-quantize --dry-run $TT \
  $BASE/gguf/Muse-Glimmer-1.5-30B-BF16.gguf $BASE/gguf/Muse-Glimmer-1.5-30B-v2-Q8attn-IQ4NL.gguf IQ4_NL 6 \
  > $LOG/quant-v2-dryrun.log 2>&1
t0=$(date +%s)
$N $BIN/llama-quantize $TT \
  $BASE/gguf/Muse-Glimmer-1.5-30B-BF16.gguf $BASE/gguf/Muse-Glimmer-1.5-30B-v2-Q8attn-IQ4NL.gguf IQ4_NL 6 \
  > $LOG/quant-v2.log 2>&1
t1=$(date +%s)
echo $((t1 - t0)) > $LOG/quant-v2.secs
echo "$(date -Is) Custom v2 quantize finished in $((t1 - t0))s." | tee -a $LOG/stage1b.log
sha256sum $BASE/gguf/Muse-Glimmer-1.5-30B-v2-Q8attn-IQ4NL.gguf | tee $LOG/v2-sha256.txt

echo "$(date -Is) CPU smoke test on our Q4_K_M..." | tee -a $LOG/stage1b.log
$N $BIN/llama-cli \
  -m $BASE/gguf/Muse-Glimmer-1.5-30B-Q4_K_M.gguf -ngl 0 -t 6 -c 2048 -n 64 --temp 0 -st \
  -p "Explain in two sentences why the sky is blue." \
  > $LOG/smoke-q4km.log 2>&1 || true

echo "$(date -Is) STAGE1B_COMPLETE" | tee -a $LOG/stage1b.log
date -Is > $LOG/stage1b.done
