#!/bin/bash
# Source build of strata-dsv41 at tag v0.2.39 (4258c7b) for sm_61 only, CUDA 12.9, g++ 14. Isolated tree.
set -euo pipefail
cd /home/dino/engines/strata-0239-dsv41
export PATH=/home/dino/cuda-12.9/bin:$PATH CUDA_HOME=/home/dino/cuda-12.9
echo START_CFG $(date -Is)
nice -n 15 cmake -S src/engine/src/dsv41 -B build-sm61 -G "Unix Makefiles" -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_C_COMPILER=/usr/bin/gcc-14 -DCMAKE_CXX_COMPILER=/usr/bin/g++-14 \
  -DCMAKE_CUDA_COMPILER=/home/dino/cuda-12.9/bin/nvcc -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++-14 \
  -DCMAKE_CUDA_ARCHITECTURES=61 -DSTRATA_BUILD_TESTS=OFF
echo START_BUILD $(date -Is)
nice -n 15 cmake --build build-sm61 --target strata-dsv41 -j 3
echo BUILD_OK $(date -Is); ls -l build-sm61/strata-dsv41; sha256sum build-sm61/strata-dsv41
