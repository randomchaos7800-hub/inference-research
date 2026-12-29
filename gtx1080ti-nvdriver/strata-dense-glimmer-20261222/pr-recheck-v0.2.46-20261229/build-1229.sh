#!/bin/bash
# Builds only, no GPU. PRs 11000 / 11018 merged with main 60ae5d102. Runs inside a memory-capped scope.
B=$HOME/work/pr1229; R=$B/r; mkdir -p $R; cd $B; : > $R/status.txt
export PATH=$B/venv/bin:$HOME/cuda-12.9/bin:$PATH CUDA_HOME=$HOME/cuda-12.9
X="-DCMAKE_CXX_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_COMPILER=$HOME/cuda-12.9/bin/nvcc"
for n in main pr ut; do echo "$n $(git -C $n rev-parse HEAD)"; done > $R/sha.txt
ut(){ cmake -G Ninja -S $1/engine/src/glimmer -B b-ut-$1 -DCMAKE_BUILD_TYPE=Release -DSTRATA_BUILD_TESTS=ON -DCMAKE_CUDA_ARCHITECTURES=61 $X > $R/ut-$1.log 2>&1 && cmake --build b-ut-$1 --target glimmer_unit_tests -j 1 >> $R/ut-$1.log 2>&1; echo "UT-$1 RC $? $(date -Is)" >> $R/status.txt; }
fat(){ (cd $B/pr && python3 tools/packaging/glimmer/build.py --backend cuda --variant cuda12 "${@:2}" --build-dir $B/b-$1 --out $B/out-$1 --jobs 2 --extra-cmake "$X" > $R/fat-$1.log 2>&1; echo "FAT-$1 RC $? $(date -Is)" >> $R/status.txt); }
ut ut & ut main & wait
fat new; fat old --cuda-archs "70;75;80;86;89;90"
echo "BUILDS_DONE $(date -Is)" >> $R/status.txt
