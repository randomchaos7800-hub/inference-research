#!/bin/bash
# Build only, no GPU: PR #11385 at its new head, same flags as build26.sh
B=$HOME/engines/strata-t26; UP=$HOME/engines/strata-glimmer-pr/up.git; H=693e0a692; cd $B
export PATH=$HOME/engines/strata-glimmer-pr/venv/bin:$HOME/cuda-12.9/bin:$PATH CUDA_HOME=$HOME/cuda-12.9
git --git-dir=$UP fetch -q https://github.com/Niko1221/Strata.git pull/11385/head:refs/heads/t27/pr11385 || exit 1
git --git-dir=$UP rev-parse t27/pr11385; [[ $(git --git-dir=$UP rev-parse --short=9 t27/pr11385) = $H ]] || { echo "head moved"; exit 1; }
[ -d src/pr11385b ] || git --git-dir=$UP worktree add -f --detach $B/src/pr11385b t27/pr11385 >/dev/null 2>&1
X="-DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_ARCHITECTURES=61 -DCMAKE_CXX_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_COMPILER=$HOME/cuda-12.9/bin/nvcc"
N="nice -n 19 ionice -c3"; s=$(date +%s)
$N cmake -G Ninja -S src/pr11385b/engine/src/nemochonk -B nemo/pr11385b $X > log/nemo-pr11385b.log 2>&1 && $N cmake --build nemo/pr11385b --target ncx ncx_cpu_expert_test -j 6 >> log/nemo-pr11385b.log 2>&1
echo "BUILD RC $? $(( $(date +%s)-s ))s"
