#!/bin/bash
# Backbone 'check' on the test-lane 1080 Ti (41:00.0) ONLY, for @waghweb (Dino approved 12-30).
# Built from audited commit 287a0ea. gpu2.flock = test-lane lock; the namespace launcher exposes only card 41.
set -euo pipefail
W=/home/dino/work/backbone-check-20261230
mkdir -p $W/home
cd $W
LIBS=/home/dino/cuda-12.9/targets/x86_64-linux/lib:/home/dino/cuda-12.9/lib64
exec flock -n /home/dino/engines/gpu2.flock sudo -n \
  /usr/bin/python3 /home/dino/nvdriver/tools/rmapi_namespace_launcher.py \
  --gpu-node 2=/dev/nvidia-rs-rmapi-gpu2 --bdf 2=0000:41:00.0 --user 1000:1000 -- \
  /bin/bash -c 'cd /home/dino/work/backbone-check-20261230 && export HOME=/home/dino BACKBONE_HOME=/home/dino/work/backbone-check-20261230/home LD_LIBRARY_PATH='"$LIBS"'; nvidia-smi -L; timeout 3600 nice -n 10 /home/dino/work/backbone-check-20261230/backbone check --yes'
