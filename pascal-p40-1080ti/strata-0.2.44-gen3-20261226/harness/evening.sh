#!/bin/bash
# after the two-card window (watched by process ID): build, Gen3 reruns, baselines, #11003. Card 0 only, production up.
T=$HOME/engines/strata-t26; cd $T; log(){ echo "$(date -Is) $*"; }
while kill -0 $1 2>/dev/null; do sleep 5; done; sleep 15
ok(){ [[ ! -e $T/STOP && "$(head -1 $HOME/GPU_OWNER)" == "serving qwen4"* ]] && systemctl is-active -q llama-qwen4; }
for i in $(seq 60); do ok && break; sleep 10; done; ok || { log "production is not serving or STOP is set, not started"; exit 1; }
UP=$HOME/engines/strata-glimmer-pr/up.git; export PATH=$HOME/engines/strata-glimmer-pr/venv/bin:$HOME/cuda-12.9/bin:$PATH CUDA_HOME=$HOME/cuda-12.9
X="-DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_ARCHITECTURES=61 -DCMAKE_CXX_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++-14 -DCMAKE_CUDA_COMPILER=$HOME/cuda-12.9/bin/nvcc"
b(){ [ -d src/$1 ] || git --git-dir=$UP worktree add -f --detach $T/src/$1 t26/$1 >/dev/null 2>&1; nice -n 19 cmake -G Ninja -S src/$1/engine/src/glimmer -B glim/$1 -DSTRATA_BUILD_TESTS=ON $X > log/glim-$1.log 2>&1 && nice -n 19 cmake --build glim/$1 --target strata-glimmer glimmer_unit_tests -j 3 >> log/glim-$1.log 2>&1; log "build $1 rc=$? $(git -C src/$1 rev-parse HEAD)"; }
log "builds start"; b narrow-base & b narrow & wait
ok && log "gen3 plan" && bash queue4.sh plan_gen3.jsonl
ok && log "baselines" && ( cd $HOME/engines/strata-w0 && bash run_w2.sh > run_w2.out 2>&1; log "baselines rc=$?" )
ok && log "11003" && bash queue4.sh plan_11003.jsonl
log "EVENING DONE owner: $(tr '\n' ';' < $HOME/GPU_OWNER)"
