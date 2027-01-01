#!/bin/bash
# p2p.sh MB REPS : byte-exact direct copy check between 0a and 41, hard time limit. Production Qwen4 must be off.
R=~/work/r0101; systemctl is-active --quiet llama-qwen4 && { echo "production still on"; exit 1; }
exec 8>~/engines/gpu0.flock 9>~/engines/gpu2.flock; flock -n 8 || { echo "0a locked"; exit 1; }; flock -n 9 || { echo "41 locked"; exit 1; }
n0=$(sudo -n dmesg | wc -l)
sudo -n /usr/bin/python3 ~/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --gpu-node 2=/dev/nvidia-rs-rmapi-gpu2 --bdf 0=0000:0a:00.0 --bdf 2=0000:41:00.0 --user 1000:1000 -- \
 /usr/bin/env CUDA_DEVICE_ORDER=PCI_BUS_ID LD_LIBRARY_PATH=$HOME/cuda-12.9/targets/x86_64-linux/lib timeout -k 5 30 $R/p2p_check $1 $2
echo "rc=$?"; sleep 1; pgrep -af p2p_check; sudo -n dmesg | tail -n +$((n0+1)) | grep -iv "bringup note" | tail -15
