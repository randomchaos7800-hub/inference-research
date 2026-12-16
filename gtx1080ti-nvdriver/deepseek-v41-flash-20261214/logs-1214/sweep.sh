#!/bin/bash
# Strata DeepSeek CPU-lane tuning sweep (Dino: "Tune it some more, the lessons will translate", 2026-12-14). Qwen4 pauses for the sweep.
set -u
W=~/engines/strata-dsv41; X=$W/build-dsv41-sm61/strata-dsv41; P=$W/pack-coder
export LD_LIBRARY_PATH="$HOME/cuda-12.9/targets/x86_64-linux/lib:$HOME/cuda-12.9/lib64"
bench-gpu take claude "strata deepseek tuning sweep" || exit 1
trap 'bench-gpu free --resume' EXIT
cd $W
for cfg in "--cpu-threads 7" "--cpu-threads 8" "--cpu-threads 7 --ssd-cache 34" "--cpu-threads 7 --ssd-policy lfu" "--cpu-threads 7 --experts 5"; do
  echo "=== $cfg"
  sudo env LD_LIBRARY_PATH=$LD_LIBRARY_PATH EXTRA="$cfg" python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:02:00.0 --user 1000:1000 -- \
    timeout 900 $HOME/engines/strata-venv/bin/python speed.py $X $P 0,1 2>&1 | grep -E "^(prompt:|decode:|decode per token|store:|ds4: RAM store:|wall s)" | cut -c1-230
  free -g | sed -n 2p
done
echo "=== SWEEP DONE"
