#!/bin/bash
set -euo pipefail
cd ~/llama.cpp-muse
nice -n 15 ionice -c3 cmake -B build-cuda \
  -DGGML_CUDA=ON \
  -DCMAKE_CUDA_ARCHITECTURES=61 \
  -DGGML_NATIVE=ON \
  -DGGML_CUDA_FA_QUANTS="f16-f16;bf16-bf16;q4_0-q4_0;q8_0-q8_0;q4_1-q4_1" \
  -DLLAMA_CURL=OFF \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_CUDA_COMPILER=/home/dino/cuda-12.9/bin/nvcc \
  -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++-14 \
  -DCMAKE_C_COMPILER=/usr/bin/gcc-14 \
  -DCMAKE_CXX_COMPILER=/usr/bin/g++-14
nice -n 15 ionice -c3 cmake --build build-cuda -j6 --target llama-server llama-bench llama-cli llama-perplexity
date -Is > ~/models/muse-glimmer15/logs/build-cuda.done
