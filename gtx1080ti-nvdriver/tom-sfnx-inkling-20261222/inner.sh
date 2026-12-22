#!/bin/bash
# Inside the nvdriver namespace launcher. Both 1080 Tis.
set -u
R=/home/dino/work/tom-sfnx-inkling-20261222/src
M=/home/dino/models/tom-inkling-20261222
Q=$M/Inkling-2-Mini-Pascal-GP104-Q4_1.gguf
D=$M/dspark-Inkling-2-Mini-Z420-Q8_0.gguf
O=/home/dino/work/tom-sfnx-inkling-20261222/run
BIN=/home/dino/llama.cpp-muse/build-cuda/bin
export LD_LIBRARY_PATH="$BIN:/home/dino/cuda-12.9/targets/x86_64-linux/lib:/home/dino/cuda-12.9/lib64:/home/dino/llama/libs:${LD_LIBRARY_PATH:-}"
mkdir -p "$O"
cd "$R"
echo "INNER_START $(date -Is)"
nvidia-smi --query-gpu=index,name,pci.bus_id,memory.total,driver_version --format=csv
(
  while true; do
    nvidia-smi --query-gpu=timestamp,index,temperature.gpu,utilization.gpu,memory.used,memory.total,clocks.gr,clocks.mem,power.draw --format=csv,noheader
    sleep 15
  done
) > "$O/smi.csv" 2>&1 &
SMI=$!
echo $SMI > "$O/smi.pid"

run() {
  local name=$1
  shift
  echo "===== $(date -Is) BEGIN $name"
  timeout -k 20 700 "$@" > "$O/$name.log" 2>&1
  local rc=$?
  echo "rc=$rc" | tee -a "$O/$name.log"
  echo "===== $(date -Is) END $name rc=$rc"
  grep -E "MEDIAN|VRAM used|error|Error|FAIL|transport|gguf|llama_model" "$O/$name.log" | head -20 || true
}

# Raw decode/prefill, no drafter. Context covers 4096 prefill + 256 gen.
run bench-nodspark bin/ink_run --model "$Q" --bench-pp 4096 --gen 256 --runs 3 --max-ctx 8192 --kv8
# His 2x1080ti preset drafter settings.
run bench-dspark bin/ink_run --model "$Q" --bench-pp 4096 --gen 256 --runs 3 --max-ctx 8192 --kv8 \
  --dspark "$D" --p-cum 0.45 --min-drafts 1

# llama.cpp on the same Q4_1 file, layer split. Row is recorded if it fails fast.
run llama-row timeout -k 15 90 "$BIN/llama-bench" -m "$Q" -ngl 99 -sm row -ts 1/1 -p 4096 -n 256 -r 1 -o jsonl
run llama-layer "$BIN/llama-bench" -m "$Q" -ngl 99 -sm layer -ts 1/1 -p 4096 -n 256 -r 3 -o jsonl

for name in reason code fact arith-17x23 arith-precedence arith-percent arith-pow arith-frac; do
  ids=$(cat "$O/prompts/$name.ids")
  run "q-$name" bin/ink_run --model "$Q" --gen 384 --runs 1 --tokens "$ids" --max-ctx 8192 --kv8 \
    --dump-tokens "$O/q-$name.tok"
done

kill "$SMI" 2>/dev/null || true
echo "INNER_END $(date -Is)"
