#!/bin/bash
# current llama.cpp for Pascal, low priority; new folder, touches no other build
set -e
D=$HOME/llama.cpp-p40; [[ -d $D ]] || git clone -q $HOME/llama.cpp-src $D
cd $D; git remote set-url origin https://github.com/ggml-org/llama.cpp; git fetch -q --tags origin master; git checkout -q FETCH_HEAD; git log -1 --format="%h %cs %s"
C=$HOME/cuda-12.9
nice -n 19 cmake -B build -DCMAKE_BUILD_TYPE=Release -DGGML_CUDA=ON -DCMAKE_CUDA_COMPILER=$C/bin/nvcc -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_ARCHITECTURES=61 -DGGML_CUDA_FORCE_MMQ=ON -DGGML_CUDA_F16=OFF -DGGML_CUDA_NCCL=OFF -DLLAMA_BUILD_TESTS=OFF > cfg.log 2>&1 || { tail -15 cfg.log; exit 1; }
export LD_LIBRARY_PATH=$C/targets/x86_64-linux/lib
nice -n 19 cmake --build build -j 12 --target llama-server llama-bench > make.log 2>&1 || { grep -iE "error" make.log | head; exit 1; }
echo BUILD_OK $(date +%T) $(ls -la build/bin/llama-server | awk '{print $5}')
