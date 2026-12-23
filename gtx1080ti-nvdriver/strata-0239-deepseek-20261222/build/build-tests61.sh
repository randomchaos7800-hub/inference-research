#!/bin/bash
set -euo pipefail
cd /home/dino/engines/strata-0239-dsv41
export PATH=/home/dino/cuda-12.9/bin:$PATH CUDA_HOME=/home/dino/cuda-12.9
nice -n 15 cmake -S src/engine/src/dsv41 -B build-tests61 -G "Unix Makefiles" -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_C_COMPILER=/usr/bin/gcc-14 -DCMAKE_CXX_COMPILER=/usr/bin/g++-14 \
  -DCMAKE_CUDA_COMPILER=/home/dino/cuda-12.9/bin/nvcc -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++-14 \
  -DCMAKE_CUDA_ARCHITECTURES=61 -DSTRATA_BUILD_TESTS=ON
nice -n 15 cmake --build build-tests61 --target ds4_q10_cuda_test ds4_q10_test ds4_mv_arch_test -j 3
echo TESTS_BUILD_OK $(date -Is)
