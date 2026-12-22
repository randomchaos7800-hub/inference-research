#!/bin/bash
# Builds only. No GPU use. PR package (default cuda12 archs), baseline arch list from the same tree, sm_61 unit tests.
set -u
B=$HOME/engines/strata-glimmer-pr
export PATH=$B/venv/bin:$HOME/cuda-12.9/bin:$PATH
export CUDA_HOME=$HOME/cuda-12.9
X="-DCMAKE_CXX_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_COMPILER=$HOME/cuda-12.9/bin/nvcc"
cd $B/src
echo "PR_START $(date -Is) $(git rev-parse HEAD)"
nice -n 10 python tools/packaging/glimmer/build.py --backend cuda --variant cuda12 --build-dir $B/build-pr --out $B/out-pr --jobs 6 --extra-cmake "$X"
echo "PR_RC $? $(date -Is)"
echo "BASE_START $(date -Is)"
nice -n 10 python tools/packaging/glimmer/build.py --backend cuda --variant cuda12 --cuda-archs "70;75;80;86;89;90" --build-dir $B/build-base --out $B/out-base --jobs 6 --extra-cmake "$X"
echo "BASE_RC $? $(date -Is)"
echo "UT_START $(date -Is)"
nice -n 10 cmake -G Ninja -S engine/src/glimmer -B $B/build-ut61 -DCMAKE_BUILD_TYPE=Release -DSTRATA_BUILD_TESTS=ON -DCMAKE_CUDA_ARCHITECTURES=61 -DGLIMMER_VERSION=0.1.90 $X "-DCMAKE_BUILD_RPATH=\$ORIGIN" && nice -n 10 cmake --build $B/build-ut61 --target glimmer_unit_tests -j 6
echo "UT_RC $? $(date -Is)"
echo ALL_DONE
