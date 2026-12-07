#!/bin/bash
# usage: q4run.sh <subcmd> args...   (runs llama <subcmd> via launcher, new image)
M=/var/lib/containers/storage/overlay/acb036c1fdcb20dfae9d9e9ea0f7372ec2a2cf2a920f8a2973529a49c4574c98/merged
export LD_LIBRARY_PATH="$M/app:$M/usr/local/cuda-12.8/targets/x86_64-linux/lib:/home/dino/llama/libs"
exec sudo env LD_LIBRARY_PATH="$LD_LIBRARY_PATH" python3 ~/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 -- $M/app/llama "$@"
