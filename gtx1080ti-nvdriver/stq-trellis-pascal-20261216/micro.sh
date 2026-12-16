#!/bin/bash
# STQ-Trellis (PAIR1) on Pascal: CPU-lane and GPU microbenchmarks, one expert / one token, against the pack's i-quants.
# Production Qwen4 stopped for the duration (bench-gpu take/free --resume). No model files read.
set -u
R=~/engines/stq-1216; mkdir -p $R
W=~/engines/strata-dsv41
CU="$HOME/cuda-12.9/targets/x86_64-linux/lib:$HOME/cuda-12.9/lib64"
LNCH="python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:02:00.0"
ts() { date +%H:%M:%S; }
gpu() {   # label, command...
  local lab=$1; shift
  echo "== $(ts) $lab"
  sudo env LD_LIBRARY_PATH=$CU $LNCH --user 1000:1000 -- timeout 300 "$@" > $R/$lab.raw 2>&1
  local rc=$?
  grep -vE "^\s*[0-9]+\. \[planned\]|^\s+(mount|/tmp|inherited)|^Mode:|^Staging" $R/$lab.raw | grep -v "^\s*$" | tail -30
  echo "   rc $rc"
  [ $rc = 124 ] && { echo "TIMEOUT in $lab"; { ps -eo pid,stat,etime,comm | awk '$4 ~ /stq|ds4|python/'; sudo dmesg | tail -30; } >> $R/wedge-state.log 2>&1; exit 8; }
}
bench-gpu take home1 "STQ-Trellis microbench" || exit 1
trap 'bench-gpu free --resume; echo "== $(ts) trap: GPU freed"' EXIT
echo "== $(ts) start"; uptime; nvidia-smi --query-gpu=index,name,clocks.sm,clocks.mem,temperature.gpu,power.draw --format=csv 2>/dev/null
echo "== $(ts) CPU lane (quiet box, GPUs idle)"
$W/build-dsv41-sm61/stq_lane_bench --check
for i in 1 2; do $W/build-dsv41-sm61/stq_lane_bench --threads 7 --experts 24; done
gpu gpu-check-n28 $W/build-stq/stq_gpu_bench --n 28 --check
gpu gpu-check-n40 $W/build-stq/stq_gpu_bench --n 40 --check
for n in 24 28 32 40; do gpu gpu-stq-n$n $W/build-stq/stq_gpu_bench --n $n; done
gpu gpu-iq $W/build-dsv41-sm61/ds4_iq_test --bench 16,29,17
for n in 28; do gpu gpu-stq-n$n-r2 $W/build-stq/stq_gpu_bench --n $n; done
gpu gpu-iq-r2 $W/build-dsv41-sm61/ds4_iq_test --bench 16,29,17
echo "== $(ts) done"
