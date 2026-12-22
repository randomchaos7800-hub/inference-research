#!/bin/bash
# build-var.sh NAME SRC_DIR "extra cuda flags"   -> $B/var/NAME/strata-glimmer (sm_61 only, test builds)
B=$HOME/engines/strata-glimmer-pr; N=$1; S=${2:-$B/src}; F=${3:-}
export PATH=$B/venv/bin:$HOME/cuda-12.9/bin:$PATH CUDA_HOME=$HOME/cuda-12.9
nice -n 10 cmake -G Ninja -S $S/engine/src/glimmer -B $B/var/$N -DCMAKE_BUILD_TYPE=Release -DSTRATA_BUILD_TESTS=OFF -DCMAKE_CUDA_ARCHITECTURES=61 -DGLIMMER_VERSION=0.1.90 -DCMAKE_CXX_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_COMPILER=$HOME/cuda-12.9/bin/nvcc "-DCMAKE_CUDA_FLAGS=-Wno-deprecated-gpu-targets $F" > $B/var/$N.log 2>&1 && nice -n 10 cmake --build $B/var/$N --target strata-glimmer -j 3 >> $B/var/$N.log 2>&1
echo "BUILD $N rc=$? $(date -Is)" >> $B/var/builds.log
