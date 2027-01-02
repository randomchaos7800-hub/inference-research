#!/bin/bash
# our #11046 branch (all three changes), sm_61 only, one compile job, memory-capped scope. No GPU.
B=~/work/g0102; mkdir -p $B/brC; cd $B/brC; tar xzf ../brC.tgz
export PATH=$HOME/work/pr1229/venv/bin:$HOME/cuda-12.9/bin:$PATH CUDA_HOME=$HOME/cuda-12.9
cmake -G Ninja -S engine/src/glimmer -B b -DCMAKE_BUILD_TYPE=Release -DSTRATA_BUILD_TESTS=OFF -DCMAKE_CUDA_ARCHITECTURES=61 -DGLIMMER_VERSION=0.1.90 -DCMAKE_CXX_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_COMPILER=$HOME/cuda-12.9/bin/nvcc -DCMAKE_CUDA_FLAGS=-Wno-deprecated-gpu-targets && cmake --build b --target strata-glimmer -j 1
echo "BRC rc=$? $(date +%T)"
