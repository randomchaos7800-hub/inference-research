#!/bin/bash
# rerun after fixing the int decode's output scale (was 4096x too large): checks and n=28 timing only
set -u
R=~/engines/stq-1216; W=~/engines/strata-dsv41
CU="$HOME/cuda-12.9/targets/x86_64-linux/lib:$HOME/cuda-12.9/lib64"
LNCH="python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:02:00.0"
ts() { date +%H:%M:%S; }
gpu() { local lab=$1; shift; echo "== $(ts) $lab"
  sudo env LD_LIBRARY_PATH=$CU $LNCH --user 1000:1000 -- timeout 300 "$@" > $R/$lab.raw 2>&1; local rc=$?
  grep -vE "^\s*[0-9]+\. \[planned\]|^\s+(mount|/tmp|inherited)|^Mode:|^Staging" $R/$lab.raw | grep -v "^\s*$" | tail -30; echo "   rc $rc"
  [ $rc = 124 ] && { echo "TIMEOUT in $lab"; exit 8; }; }
bench-gpu take home1 "STQ-Trellis microbench (int-decode scale fix)" || exit 1
trap 'bench-gpu free --resume; echo "== $(ts) trap: GPU freed"' EXIT
gpu fix-check-n28 $W/build-stq/stq_gpu_bench --n 28 --check
gpu fix-check-n40 $W/build-stq/stq_gpu_bench --n 40 --check
gpu fix-stq-n28 $W/build-stq/stq_gpu_bench --n 28
echo "== $(ts) done"
