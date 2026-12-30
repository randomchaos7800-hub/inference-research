#!/bin/bash
# three ncx builds for sm_61, one compile job, lowest priority; the memory cap is set by the caller
cd $HOME/work/pp1229; R=$HOME/work/pr1229/main; export PATH=$HOME/work/pr1229/venv/bin:$HOME/engines/strata-glimmer-pr/venv/bin:$HOME/cuda-12.9/bin:$PATH CUDA_HOME=$HOME/cuda-12.9 TMPDIR=$HOME/work/pp1229/tmp; mkdir -p tmp log
git -C $R fetch -q $PWD/pp.bundle ncx-pp-pascal:pp-cand refs/tags/pp-mid:refs/tags/pp-mid
X="-DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_ARCHITECTURES=61-real -DCMAKE_CXX_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_COMPILER=$HOME/cuda-12.9/bin/nvcc"
: > status.txt
for t in main:60ae5d102 mid:c0110961eefb284144cda6787b0c15c7f1ffecdc cand:1d9d9b618136db9780eef309f5178235cb14a1b5; do n=${t%%:*}; [ -d src-$n ] || git -C $R worktree add -q --detach $PWD/src-$n ${t#*:}; done
one(){ n=$1; s=$(date +%s); mkdir -p tmp/$n; export TMPDIR=$PWD/tmp/$n
 cmake -G Ninja -S src-$n/engine/src/nemochonk -B b-$n $X > log/$n.log 2>&1 && cmake --build b-$n --target ncx nc_unit_test -j 2 >> log/$n.log 2>&1 || cmake --build b-$n --target ncx nc_unit_test -j 1 >> log/$n.log 2>&1; echo "$n RC $? $(($(date +%s)-s))s $(git -C src-$n rev-parse HEAD)" >> status.txt; }
one main & one mid & one cand & wait
cat /sys/fs/cgroup$(cut -d: -f3 /proc/self/cgroup)/memory.peak >> status.txt; echo ALL_DONE >> status.txt
