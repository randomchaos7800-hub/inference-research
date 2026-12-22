#!/bin/bash
# sudo resets the environment. This wrapper is the process the namespace launcher execs.
export LD_LIBRARY_PATH="/home/dino/engines/strata-0238/engine:/home/dino/cuda-12.9/targets/x86_64-linux/lib:/home/dino/cuda-12.9/lib64${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export CUDA_DEVICE_ORDER=PCI_BUS_ID
exec /home/dino/engines/strata-0238/build-sm61/strata-glimmer "$@"
