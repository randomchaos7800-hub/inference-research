#!/bin/bash
set -u
D=~/models/dsv41-coder; M=$D/DeepSeek-V4.1-Flash-1017-GSQ-RCO-Coder-IQ2_XXS-00001-of-00006.gguf; B=$HOME/llama.cpp-src/build
export LD_LIBRARY_PATH="$B/bin:$HOME/cuda-12.9/targets/x86_64-linux/lib:$HOME/cuda-12.9/lib64:/home/dino/llama/libs"
L="sudo env LD_LIBRARY_PATH=$LD_LIBRARY_PATH python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:02:00.0 --"
bench-gpu take claude "deepseek answer check" >/dev/null || exit 1
trap 'bench-gpu free --resume >/dev/null' EXIT
$L $B/bin/llama-cli -m $M -ngl 99 -ncmoe 40 -ts 1,1 -c 4096 -ub 256 -fa on -t 7 -n 400 --temp 0 -st --reasoning off -p "Write a Python function that returns the nth Fibonacci number iteratively. Reply with only the code." 2>&1 | grep -vE "planned|^\s+(mount|write_file|inherited|mkdir|/tmp)|^(Mode|Staging)|^llama_|^load|^print_info|^ggml_|^common_|^build|^system_info" | tail -30
