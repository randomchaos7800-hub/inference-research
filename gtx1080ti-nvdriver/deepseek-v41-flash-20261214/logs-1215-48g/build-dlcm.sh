#!/bin/bash
# Second Strata DSV41 binary with -Xptxas -dlcm=ca (cache global loads in L1). Same settings as build-dsv41-sm61.
set -eu
cd ~/engines/strata-dsv41
export PATH=$HOME/cuda-12.9/bin:$PATH
cmake -S . -B build-dsv41-sm61-dlcm -G "Unix Makefiles" -DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_ARCHITECTURES=61 \
  -DCMAKE_CUDA_COMPILER=$HOME/cuda-12.9/bin/nvcc -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++-14 -DCMAKE_CXX_COMPILER=/usr/bin/g++-14 -DCMAKE_C_COMPILER=/usr/bin/cc \
  "-DCMAKE_CUDA_FLAGS=-Xptxas -dlcm=ca" \
  -DSTRATA_BUILD_DSV41=ON -DSTRATA_ENABLE_CUDA=ON -DSTRATA_EXPERIMENTAL_SM60=ON -DSTRATA_GEOMETRY=flash_next \
  -DSTRATA_AMD_COMMUNITY_TUNING=ON -DSTRATA_MMQ_KQUANTS=ON -DSTRATA_MMQ_TQ_OVERLAY=ON -DSTRATA_NATIVE_EXPERTS=ON -DSTRATA_Q6K_EXPERTS=ON \
  -DSTRATA_BUILD_TESTS=OFF -DSTRATA_BUILD_SPLIT=OFF -DSTRATA_PORTABLE=OFF -DSTRATA_PREFILL_MMQ=OFF -DSTRATA_MMQ_TAB=OFF -DSTRATA_WERROR=OFF -DGGML_CUDA=OFF
nice -n 10 make -C build-dsv41-sm61-dlcm -j6 strata-dsv41
ls -la build-dsv41-sm61-dlcm/strata-dsv41
