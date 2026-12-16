#!/bin/bash
# Test 2: Qwen3-Coder-Next 80B-A3B Q4_K_M (48.7 GB) on llama.cpp, 2x 1080 Ti, experts partly on CPU.
set -u
R=~/engines/bench-queue-1215/t2-qwen3next; mkdir -p $R/logs
M=~/models/qwen3-coder-next/Qwen_Qwen3-Coder-Next-Q4_K_M.gguf
CU="$HOME/cuda-12.9/targets/x86_64-linux/lib:$HOME/cuda-12.9/lib64"
LNCH="python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:02:00.0 --user 1000:1000"
FILT='planned|^\s+(mount|write_file|inherited|mkdir|/tmp)|^(Mode|Staging)'
ts() { date +%H:%M:%S; }
state_dump() {
  { echo "== $(date) state after timeout in $1"; ps -eo pid,stat,etime,comm,args | awk '$4 ~ /strata|llama|python/'
    lsmod | awk '$1 ~ /nvidia/'; sudo dmesg | tail -40; free -g; } >> $R/logs/wedge-state.log 2>&1
}
bench() {   # label build fusion_env ncmoe ts(a/b)
  local lab=$1 B=~/$2/build/bin fe=$3 n=$4 tsp=$5
  echo "== $(ts) llama-bench $lab ($2, ${fe:-fusion on}) -ncmoe $n -ts $tsp"
  sudo env $fe LD_LIBRARY_PATH=$B:$CU $LNCH -- timeout 900 $B/llama-bench -m $M -ngl 99 -ncmoe $n -ts $tsp -fa on -t 7 -p 512 -n 64 -r 2 > $R/logs/bench-$lab.log 2>&1
  local rc=$?; [ $rc = 124 ] && state_dump "bench $lab"
  grep -E "^\| (model|qwen3next)" $R/logs/bench-$lab.log | sed 's/^/   /'
  grep -aiE "error|out of memory|too many resources|abort|failed" $R/logs/bench-$lab.log | grep -vE "$FILT" | head -4 | sed 's/^/   ! /'
  echo "   rc $rc"; return $rc
}
tg() { awk -F'|' '/tg64/{gsub(/ /,"",$(NF-1)); split($(NF-1),a,"±"); print a[1]}' $R/logs/bench-$1.log; }

bench-gpu take claude "test2 qwen3-coder-next llama.cpp" || exit 1
trap 'sudo kill -INT $(ps -eo pid,comm | awk '"'"'$2=="llama-server"{print $1}'"'"') 2>/dev/null; sleep 5; bench-gpu free --resume' EXIT
echo "== $(ts) start"; free -g | sed -n 2p
# 1. which build: Dec 7 (aa16847) without the fusion workaround, at a split that fits.
# -ncmoe N keeps layers 0..N-1's experts on the CPU; -ts decides which layers each card holds, so experts land only on
# the card holding layers >= N. ~1.03 GB of experts a layer. Configs: (ncmoe, ts) with the GPU-expert layers shared out.
if bench new-38-1x1 llama.cpp-new "" 38 1/1 && [ -n "$(tg new-38-1x1)" ]; then BUILD=llama.cpp-new; FE=""; P=new
else BUILD=llama.cpp-1215; FE="GGML_CUDA_DISABLE_FUSION=1"; P=b1215; bench b1215-38-1x1 $BUILD $FE 38 1/1; fi
echo "== using $BUILD ${FE}"
best=38; bestts=1/1; besttg=$(tg $P-38-1x1); besttg=${besttg:-0}
for c in 34:41/7 32:40/8 30:39/9 28:38/10; do
  n=${c%%:*}; t2=${c#*:}; lab=$P-$n-${t2/\//x}
  bench $lab $BUILD "$FE" $n $t2 || continue
  t=$(tg $lab); [ -z "$t" ] && continue
  awk -v a=$t -v b=$besttg 'BEGIN{exit !(a>b)}' && { best=$n; bestts=$t2; besttg=$t; }
done
echo "== best -ncmoe $best -ts $bestts (tg64 $besttg)"
# 3. the other build at the best setting, for comparison
if [ $BUILD = llama.cpp-new ]; then bench b1215-best llama.cpp-1215 "GGML_CUDA_DISABLE_FUSION=1" $best $bestts
else bench new-best llama.cpp-new "" $best $bestts; fi
# 4. server, 16K context, quality + speed prompt at temperature 0
for n in $best $((best+1)) $((best+2)); do
  B=~/$BUILD/build/bin
  echo "== $(ts) llama-server $BUILD -ncmoe $n -ts $bestts -c 16384"
  sudo env $FE LD_LIBRARY_PATH=$B:$CU $LNCH -- timeout 2400 $B/llama-server -m $M -ngl 99 -ncmoe $n -ts ${bestts/\//,} -c 16384 -fa on -t 7 -np 1 --jinja \
     --host 127.0.0.1 --port 8099 --no-webui > $R/logs/server-ncmoe$n.log 2>&1 &
  up=0
  for i in $(seq 1 120); do sleep 5; curl -s -m 3 127.0.0.1:8099/health | grep -q '"ok"' && { up=1; break; }
    ps -eo comm | awk '$1=="llama-server"{f=1} END{exit !f}' || break; done
  if [ $up = 1 ]; then
    echo "   loaded at $(ts)"; timeout 1800 python3 $R/client.py $R/quality-ncmoe$n; [ $? = 124 ] && state_dump "client"
    sudo kill -INT $(ps -eo pid,comm | awk '$2=="llama-server"{print $1}') 2>/dev/null
    for i in $(seq 1 30); do ps -eo comm | awk '$1=="llama-server"{f=1} END{exit !f}' || break; sleep 2; done
    if ps -eo comm | awk '$1=="llama-server"{f=1} END{exit !f}'; then state_dump "server shutdown"; sudo kill -9 $(ps -eo pid,comm | awk '$2=="llama-server"{print $1}'); sleep 5; fi
    grep -aE "CUDA[01] (model|KV|compute) buffer size|load_tensors:.*CUDA" $R/logs/server-ncmoe$n.log | head -8 | sed 's/^/   /'
    break
  else echo "   server did not come up"; grep -avE "$FILT" $R/logs/server-ncmoe$n.log | grep -aiE "error|memory|fail" | tail -4; fi
done
echo "== $(ts) done"; free -g | sed -n 2p
