#!/bin/bash
# Builds only, no GPU. sm_61, CUDA 12.9, g++-14. Two lanes, lowest priority.
B=$HOME/engines/strata-t26; UP=$HOME/engines/strata-glimmer-pr/up.git; mkdir -p $B/log; cd $B
export PATH=$HOME/engines/strata-glimmer-pr/venv/bin:$HOME/cuda-12.9/bin:$PATH CUDA_HOME=$HOME/cuda-12.9
X="-DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_ARCHITECTURES=61 -DCMAKE_CXX_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_COMPILER=$HOME/cuda-12.9/bin/nvcc"
N="nice -n 19 ionice -c3"; : > status.txt
tree(){ [ -d src/$1 ] || git --git-dir=$UP worktree add -f --detach $B/src/$1 t26/$1 >/dev/null 2>&1; }
nemo(){ s=$(date +%s); $N cmake -G Ninja -S src/$1/engine/src/nemochonk -B nemo/$1 $X > log/nemo-$1.log 2>&1 && $N cmake --build nemo/$1 --target ncx ncx_cpu_expert_test -j 3 >> log/nemo-$1.log 2>&1; echo "nemo-$1 RC $? $(( $(date +%s)-s ))s $(git -C src/$1 rev-parse HEAD)" >> status.txt; }
glim(){ s=$(date +%s); $N cmake -G Ninja -S src/$1/engine/src/glimmer -B glim/$1 -DSTRATA_BUILD_TESTS=ON $X > log/glim-$1.log 2>&1 && $N cmake --build glim/$1 --target strata-glimmer glimmer_unit_tests -j 2 >> log/glim-$1.log 2>&1; echo "glim-$1 RC $? $(( $(date +%s)-s ))s $(git -C src/$1 rev-parse HEAD)" >> status.txt; }
for t in main pr11636 pr11758 pr11385 pr11605 pr11757 pr11351 pr11172 pr11743 pr10672 base10672 pr10657 base10657; do tree $t; done
( for t in main pr11385 pr10672 base10672 pr11636 pr11605 pr10657 base10657 pr11351 pr11172; do nemo $t; done ) &
( for t in main pr11758 pr11757 pr11743; do glim $t; done ) &
wait; echo "ALL_DONE $(date -Is)" >> status.txt
