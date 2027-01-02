#!/bin/bash
# build.sh: Strata v0.2.49 + PR 13211 + PR 13212, q4_lite, sm_61. CPU only. Run only through start.sh (memory cap + watchdog).
set -euo pipefail
cd ~/work/r0102/tp2v49
export PATH=$HOME/cuda-12.9/bin:$PATH CUDA_HOME=$HOME/cuda-12.9 CUDA_VISIBLE_DEVICES=
git -C src rev-parse HEAD p13211 p13212; date
cmake -S src/engine -B b -G "Unix Makefiles" -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=/usr/bin/gcc-14 -DCMAKE_CXX_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_COMPILER=$HOME/cuda-12.9/bin/nvcc -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_ARCHITECTURES=61 -DSTRATA_ENABLE_CUDA=ON -DSTRATA_GEOMETRY=q4_lite -DSTRATA_NATIVE_EXPERTS=ON -DSTRATA_EXPERIMENTAL_SM60=ON -DSTRATA_PORTABLE=OFF -DSTRATA_BUILD_TESTS=OFF -DSTRATA_BUILD_INKLING=OFF
cmake --build b --target strata -j 3
ls -l b/strata; sha256sum b/strata; date; echo BUILD_OK
