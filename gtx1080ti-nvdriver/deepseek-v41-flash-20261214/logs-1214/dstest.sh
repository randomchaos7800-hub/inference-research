#!/bin/bash
# DeepSeek V4.1 Flash 1017 Coder IQ2_XXS on 2x 1080 Ti, Engram mmapped from NVMe. Dino OK'd pausing Qwen4 (2026-12-14).
set -u
D=~/models/dsv41-coder; M=$D/DeepSeek-V4.1-Flash-1017-GSQ-RCO-Coder-IQ2_XXS-00001-of-00006.gguf
B=$HOME/llama.cpp-src/build; LOG=$D/dstest-$(date +%H%M).log
export LD_LIBRARY_PATH="$B/bin:$HOME/cuda-12.9/targets/x86_64-linux/lib:$HOME/cuda-12.9/lib64:/home/dino/llama/libs"
L="sudo env LD_LIBRARY_PATH=$LD_LIBRARY_PATH python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:02:00.0 --"
bench-gpu take claude "deepseek v4.1 coder test" || exit 1
trap 'bench-gpu free --resume' EXIT
{ echo "== $(date) free:"; free -g | sed -n 2p
  for ncmoe in 40 34 28; do
    echo "== ncmoe $ncmoe"
    timeout 1500 $L $B/bin/llama-bench -m $M -ngl 99 -ncmoe $ncmoe -fa on -t 7 -p 512 -n 64 -r 1 2>&1 | grep -vE '^(ggml_cuda_init|  Device|load_backend)' | tail -8
  done
  echo "== quick answer check"
  timeout 600 $L $B/bin/llama-cli -m $M -ngl 99 -ncmoe 34 -fa on -t 7 -n 120 -no-cnv --temp 0 -p "Write a Python function that returns the nth Fibonacci number iteratively." 2>&1 | tail -25
} | tee $LOG
