#!/bin/bash
B=/home/dino/engines/strata-0239-dsv41
sudo -n /usr/bin/python3 /home/dino/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --user 1000:1000 -- /bin/bash -c "export CUDA_DEVICE_ORDER=PCI_BUS_ID LD_LIBRARY_PATH=/home/dino/cuda-12.9/targets/x86_64-linux/lib:/home/dino/cuda-12.9/lib64; timeout 300 $B/build-tests61/ds4_q10_cuda_test" > $B/runs/ut/ds4_q10_cuda_test.txt 2>&1
echo "ds4_q10_cuda_test rc=$?" | tee -a $B/runs/ut/ds4_q10_cuda_test.txt
