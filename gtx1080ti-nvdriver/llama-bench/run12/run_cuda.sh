#!/bin/bash
set -euo pipefail
cd "$HOME/nvdriver"
sudo -n timeout 420 python3 tools/rmapi_namespace_launcher.py \
  --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 \
  --bdf 0=0000:01:00.0 \
  -- python3 "$@"
