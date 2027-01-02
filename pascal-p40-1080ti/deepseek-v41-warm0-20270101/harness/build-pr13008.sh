#!/bin/bash
# PR 13008 head and, from the same tree with only its file put back, the v0.2.48 base: strata-dsv41, sm_61, CUDA 12.9
set -euo pipefail
mkdir -p ~/work/r0102; cd ~/work/r0102
export PATH=$HOME/cuda-12.9/bin:$PATH CUDA_HOME=$HOME/cuda-12.9
[[ -d src/.git ]] || git init -q src
cd src; git fetch -q --depth 3 https://github.com/Niko1221/Strata.git b8c959ba1 2>/dev/null || git fetch -q --depth 3 https://github.com/Niko1221/Strata.git pull/13008/head
git checkout -q FETCH_HEAD; git rev-parse HEAD; git log --oneline -3; git diff --stat HEAD~2 HEAD; cd ..
nice -n 15 cmake -S src/engine/src/dsv41 -B build-ds -G "Unix Makefiles" -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=/usr/bin/gcc-14 -DCMAKE_CXX_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_COMPILER=$HOME/cuda-12.9/bin/nvcc -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_ARCHITECTURES=61 -DSTRATA_ENABLE_CUDA=ON
nice -n 15 cmake --build build-ds --target strata-dsv41 -j 3
mkdir -p pr base; cp build-ds/strata-dsv41 pr/; (cd src; git checkout -q HEAD~2 -- engine/src/dsv41/ds4_model.cu)
nice -n 15 cmake --build build-ds --target strata-dsv41 -j 3; cp build-ds/strata-dsv41 base/; (cd src; git checkout -q HEAD -- engine/src/dsv41/ds4_model.cu)
sha256sum pr/strata-dsv41 base/strata-dsv41; echo BUILD_OK
