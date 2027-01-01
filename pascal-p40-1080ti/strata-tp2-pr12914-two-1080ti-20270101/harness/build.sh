#!/bin/bash
# PR 12914 head (contains 12889), q4_lite, sm_61 only
set -euo pipefail
cd ~/work/r0101
export PATH=$HOME/cuda-12.9/bin:$PATH CUDA_HOME=$HOME/cuda-12.9
git init -q src; cd src; git fetch -q --depth 1 https://github.com/Niko1221/Strata.git pull/12914/head; git checkout -q FETCH_HEAD; git rev-parse HEAD; cd ..
nice -n 15 cmake -S src/engine -B build-pr -G "Unix Makefiles" -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=/usr/bin/gcc-14 -DCMAKE_CXX_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_COMPILER=$HOME/cuda-12.9/bin/nvcc -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_ARCHITECTURES=61 -DSTRATA_ENABLE_CUDA=ON -DSTRATA_GEOMETRY=q4_lite -DSTRATA_NATIVE_EXPERTS=ON -DSTRATA_EXPERIMENTAL_SM60=ON -DSTRATA_PORTABLE=OFF -DSTRATA_BUILD_TESTS=OFF -DSTRATA_BUILD_INKLING=OFF
nice -n 15 cmake --build build-pr --target strata -j 8
ls -l build-pr/strata; sha256sum build-pr/strata; echo BUILD_OK
