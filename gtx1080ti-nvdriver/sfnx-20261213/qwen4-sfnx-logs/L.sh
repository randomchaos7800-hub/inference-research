#!/bin/bash
exec sudo prlimit --memlock=unlimited:unlimited python3 /home/dino/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 0=0000:01:00.0 --bdf 1=0000:02:00.0 --user 1000:1000 -- /home/dino/hypo-sfnx/fnxenv.sh "$@"
