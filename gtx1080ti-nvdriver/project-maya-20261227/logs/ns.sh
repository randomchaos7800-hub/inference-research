#!/bin/bash
# ns.sh one|two <cmd...>: run under the nvdriver namespace launcher. one = spare 41:00.0, two = 0a + 41. The P40 is never exposed.
m=$1; shift
N=(--gpu-node 2=/dev/nvidia-rs-rmapi-gpu2 --bdf 2=0000:41:00.0)
[ $m = two ] && N=(--gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:0a:00.0 "${N[@]}")
exec sudo -n env MAYA_UPDATE_CHECK=0 HF_HUB_DISABLE_TELEMETRY=1 HOME=$HOME PATH=$HOME/cuda-12.9/bin:$PATH LD_LIBRARY_PATH=$HOME/cuda-12.9/targets/x86_64-linux/lib:$HOME/cuda-12.9/lib64 \
  python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py "${N[@]}" --user 1000:1000 -- "$@"
