#!/bin/bash
# usage: crun.sh BUILDDIR server args   (custom build)
B=$HOME/llama.cpp-src/$1; shift
S=$1; shift
export LD_LIBRARY_PATH="$B/bin:$HOME/cuda-12.9/targets/x86_64-linux/lib:$HOME/cuda-12.9/lib64:/home/dino/llama/libs"
exec sudo env LD_LIBRARY_PATH="$LD_LIBRARY_PATH" python3 ~/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 -- $B/bin/llama-$S "$@"
