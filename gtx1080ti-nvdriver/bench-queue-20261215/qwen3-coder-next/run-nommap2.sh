#!/bin/bash
# Test 2 extra: same llama-bench with --no-mmap (-lm none), so the CPU-side experts are read into RAM once instead of
# page-faulted from the 48.7 GB file through a 46 GB page cache. llama.cpp-new (aa16847), fusion on.
set -u
R=~/engines/bench-queue-1215/t2-qwen3next
M=~/models/qwen3-coder-next/Qwen_Qwen3-Coder-Next-Q4_K_M.gguf
B=~/llama.cpp-new/build/bin
CU="$HOME/cuda-12.9/targets/x86_64-linux/lib:$HOME/cuda-12.9/lib64"
LNCH="python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:02:00.0 --user 1000:1000"
for i in $(seq 1 60); do curl -s -m 3 <lan-ip>:8040/health | grep -q '"ok"' && break; sleep 5; done
bench-gpu take claude "test2 extra qwen3-coder-next no-mmap" || exit 1
trap 'bench-gpu free --resume' EXIT
for c in 30:39/9 34:41/7; do
  n=${c%%:*}; t2=${c#*:}; lab=nommap-$n-${t2/\//x}
  echo "== $(date +%T) llama-bench $lab -lm none -ncmoe $n -ts $t2"
  sudo env LD_LIBRARY_PATH=$B:$CU $LNCH -- timeout 900 $B/llama-bench -m $M -lm none -ngl 99 -ncmoe $n -ts $t2 -fa on -t 7 -p 512 -n 64 -r 3 > $R/logs/bench-$lab.log 2>&1
  echo "   rc $?"; grep -E "^\| qwen3next" $R/logs/bench-$lab.log | sed 's/^/   /'
  grep -aiE "out of memory|error|failed" $R/logs/bench-$lab.log | head -3 | sed 's/^/   ! /'
  free -g | sed -n 2p | sed 's/^/   /'
done
