#!/bin/bash
export LD_LIBRARY_PATH=/home/dino/engines/strata-glimmer-pr/out-m44-pr1/0.1.96-linux-x86_64-cuda-cuda12 CUDA_DEVICE_ORDER=PCI_BUS_ID
exec /home/dino/engines/strata-glimmer-pr/out-m44-pr1/0.1.96-linux-x86_64-cuda-cuda12/strata-glimmer "$@"
