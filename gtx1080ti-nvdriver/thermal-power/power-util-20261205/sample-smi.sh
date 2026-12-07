#!/bin/bash
# Usage: sample-smi.sh ours|stock CSV ERR
set -u
mode=$1
csv=$2
err=$3
export LC_ALL=C
exec 2>>"$err"
{
  if [[ "$mode" == ours ]]; then
    sudo python3 "$HOME/nvdriver/tools/rmapi_namespace_launcher.py" \
      --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 \
      --bdf 0=0000:01:00.0 -- \
      stdbuf -oL nvidia-smi \
        --query-gpu=power.draw,clocks.sm,clocks.mem,temperature.gpu,utilization.gpu,utilization.memory,pstate \
        --format=csv,noheader,nounits -l 1
  else
    stdbuf -oL nvidia-smi \
      --query-gpu=power.draw,clocks.sm,clocks.mem,temperature.gpu,utilization.gpu,utilization.memory,pstate \
      --format=csv,noheader,nounits -l 1
  fi
} | python3 -u -c '
import sys, time
path = sys.argv[1]
with open(path, "w", buffering=1) as out:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        out.write("%.6f,%s\n" % (time.time(), line))
        out.flush()
' "$csv"
