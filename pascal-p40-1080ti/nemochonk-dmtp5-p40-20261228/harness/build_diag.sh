#!/bin/bash
cd ~/engines/ncx-diag-12112; export PATH=$HOME/cuda-12.9/bin:$PATH CUDACXX=$HOME/cuda-12.9/bin/nvcc; trap "echo BUILD_DONE" EXIT
date; nice -n 15 cmake -S src/engine/src/nemochonk -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_ARCHITECTURES=61 -DCMAKE_CXX_COMPILER=g++-14 -DCMAKE_CUDA_HOST_COMPILER=g++-14 -DCUDAToolkit_ROOT=$HOME/cuda-12.9 && nice -n 15 cmake --build build --target ncx -j 6; echo rc=$?; date; ls -l build/ncx; sha256sum build/ncx
