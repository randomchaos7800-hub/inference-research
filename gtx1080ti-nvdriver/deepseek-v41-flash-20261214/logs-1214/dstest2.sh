#!/bin/bash
# Round 2: even split across both cards, a few expert layers on GPU, plus a real answer. Dino OK'd pausing Qwen4 for the test (2026-12-14).
set -u
D=~/models/dsv41-coder; M=$D/DeepSeek-V4.1-Flash-1017-GSQ-RCO-Coder-IQ2_XXS-00001-of-00006.gguf
B=$HOME/llama.cpp-src/build
export LD_LIBRARY_PATH="$B/bin:$HOME/cuda-12.9/targets/x86_64-linux/lib:$HOME/cuda-12.9/lib64:/home/dino/llama/libs"
L="sudo env LD_LIBRARY_PATH=$LD_LIBRARY_PATH python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:02:00.0 --"
bench-gpu take claude "deepseek v4.1 coder test r2" || exit 1
trap 'bench-gpu free --resume' EXIT
for ncmoe in 38 36; do
  echo "== ncmoe $ncmoe ts 1,1"
  timeout 1500 $L $B/bin/llama-bench -m $M -ngl 99 -ncmoe $ncmoe -ts 1,1 -fa on -t 7 -p 512 -n 64 -r 1 2>&1 | grep -E '^\| |error|out of memory' | tail -4
done
echo "== answer (ncmoe 40)"
timeout 900 $L $B/bin/llama-cli -m $M -ngl 99 -ncmoe 40 -ts 1,1 -fa on -t 7 -n 220 --temp 0 -st -p "Write a Python function that returns the nth Fibonacci number iteratively. Reply with only the code." 2>&1 | grep -vE '^(llama_|load|print_info|ggml_|common_|main:|sampler|generate|system_info|build:|0\.|[0-9]+\. \[planned\]|  )' | tail -30
echo "== perf line"; grep -h "eval time" /dev/null
