#!/bin/bash
# env wrapper for running sFNX under the rmapi namespace launcher (sudo strips env)
export HOME=/home/dino PATH=/usr/bin:/bin:/home/dino/cuda-12.9/bin
export LD_LIBRARY_PATH=/home/dino/cuda-12.9/targets/x86_64-linux/lib:/home/dino/cuda-12.9/lib64
export CUDA_DEVICE_ORDER=PCI_BUS_ID
if [ "${FNXENV_CFG:-1}" = 1 ]; then
export FNX_EXPERT_PROFILE=data/expert-routes-qwen4-35b.bin FNX_EXPERT_RAM_GIB=3 FNX_CPU_EXPERTS=0 FNX_ARENA=1 \
  FNX_ENGINE_RESERVE_MIB=1600 FNX_MTP_RESERVE_MIB=256 FNX_GPU1_RESERVE_MIB=1024 FNX_ARENA_RESERVE_MIB=512 \
  FNX_PF_ROWS=256 FNX_LMHEAD_6P2=1 FNX_MOE_Q8S=1 FNX_DF2_FASTHEAD=64 FNX_DF2_PCUM=0.50 FNX_SKIP_BAR1_CHECK=1 FNX_MLOCK_SOFT=1
fi
cd /home/dino/hypo-sfnx/src
exec "$@"
