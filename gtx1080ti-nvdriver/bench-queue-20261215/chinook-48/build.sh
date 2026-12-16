#!/bin/bash
# Chinook v0.14.0 + #48 (682c2ff, adds --fnfl-prompt-chunk) for sm_61. Own worktree + own CPU ggml; same cmake line as 0.9.4.
set -ex
export PKG_CONFIG_PATH=$HOME/engines/ucx-prefix/lib/pkgconfig
export PATH=$HOME/cuda-12.9/bin:$PATH CUDAToolkit_ROOT=$HOME/cuda-12.9 LD_LIBRARY_PATH=$HOME/engines/ucx-prefix/lib:$HOME/cuda-12.9/targets/x86_64-linux/lib:$HOME/cuda-12.9/lib64
export CPATH=$HOME/torch-venv/lib/python3.13/site-packages/nvidia/nvtx/include
# wait for the strata -dlcm build to finish (CPU contention)
while ps -eo comm,args | awk '$1=="bash" && $0 ~ /build-dlcm.sh/{f=1} END{exit !f}'; do sleep 20; done
cd ~/engines/chinook-0140p48
git log -1 --format="%h %s"
[ -f build-fnflggml/lib/libggml.a ] || ./tools/build-ggml-cpu.sh $PWD/build-fnflggml
cmake -S $PWD -B $PWD/build-sm61 -G "Unix Makefiles" -DCMAKE_BUILD_TYPE=Release -DFNFL_MODEL=qwen4 -DFNFL_PASCAL=ON -DLLAMA_BUILD_UI=OFF -DLLAMA_USE_PREBUILT_UI=OFF -DFNFL_GGML_DIR=$PWD/build-fnflggml -DFNFL_HIP=OFF -DCMAKE_CUDA_ARCHITECTURES=61 -DCMAKE_C_COMPILER=gcc-14 -DCMAKE_CXX_COMPILER=g++-14 -DCMAKE_CUDA_HOST_COMPILER=g++-14 -DCMAKE_CUDA_COMPILER=$HOME/cuda-12.9/bin/nvcc
nice -n 10 cmake --build build-sm61 --target llama-server fnfl-adaptive-test fnfl-safety -j 6
nice -n 10 cmake --build build-sm61 --target fnfl-prompt-chunk-test -j 6 || echo "no fnfl-prompt-chunk-test target"
build-sm61/bin/fnfl-adaptive-test | tail -2
build-sm61/bin/fnfl-safety state-blob-test | tail -2
[ -x build-sm61/bin/fnfl-prompt-chunk-test ] && build-sm61/bin/fnfl-prompt-chunk-test | tail -3
build-sm61/bin/llama-server --help 2>&1 | grep -E "prompt-chunk|resident" | head
echo BUILD-DONE
