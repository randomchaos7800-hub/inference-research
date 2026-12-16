#!/bin/bash
set -u
R=~/engines/bench-queue-1215-64g/t2-qwen3next
M=~/models/qwen3-coder-next/Qwen_Qwen3-Coder-Next-Q4_K_M.gguf
B=~/llama.cpp-new/build/bin
CU="$HOME/cuda-12.9/targets/x86_64-linux/lib:$HOME/cuda-12.9/lib64"
LNCH="python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:02:00.0 --user 1000:1000"
bench-gpu take home1 "64GB rerun t2 mmap" || exit 1
trap "bench-gpu free --resume" EXIT
for c in 38:1/1 30:39/9; do
  n=${c%%:*}; t2=${c#*:}; lab=mmap-$n-${t2/\//x}
  echo "== $(date +%T) llama-bench $lab -ncmoe $n -ts $t2"; s=$(date +%s)
  sudo env LD_LIBRARY_PATH=$B:$CU $LNCH -- timeout 900 $B/llama-bench -m $M -ngl 99 -ncmoe $n -ts $t2 -fa on -t 7 -p 512 -n 64 -r 2 > $R/logs/bench-$lab.log 2>&1
  echo "   rc $? total_s $(( $(date +%s)-s ))"; grep -E "^\| qwen3next" $R/logs/bench-$lab.log | sed "s/^/   /"
  grep -aiE "out of memory|error|failed" $R/logs/bench-$lab.log | head -3 | sed "s/^/   ! /"
  free -g | sed -n 2p | sed "s/^/   /"
  echo "   safety corr=$(sudo -n btrfs device stats / | awk "/corruption/{print \$2}") csum=$(sudo -n dmesg | grep -c "csum failed")"
done
