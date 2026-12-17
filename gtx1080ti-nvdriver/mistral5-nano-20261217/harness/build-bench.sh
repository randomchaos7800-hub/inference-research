#!/bin/bash
cd ~/llama.cpp-nemochonk
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=61 -DCMAKE_CUDA_COMPILER=$HOME/cuda-12.9/bin/nvcc -DCMAKE_C_COMPILER=gcc-14 -DCMAKE_CXX_COMPILER=g++-14 -DCMAKE_CUDA_HOST_COMPILER=g++-14 -DGGML_NATIVE=ON -DCMAKE_EXE_LINKER_FLAGS=-Wl,-rpath-link,$HOME/cuda-12.9/lib64:$HOME/cuda-12.9/targets/x86_64-linux/lib -DCMAKE_SHARED_LINKER_FLAGS=-Wl,-rpath-link,$HOME/cuda-12.9/lib64:$HOME/cuda-12.9/targets/x86_64-linux/lib -DLLAMA_BUILD_UI=OFF -DLLAMA_CURL=OFF && \
nice cmake --build build -j 6 --target llama-server llama-cli llama-bench && echo BUILD_OK
