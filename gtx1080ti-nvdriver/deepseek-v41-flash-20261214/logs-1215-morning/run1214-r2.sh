#!/bin/bash
# DeepSeek V4.1 Flash 1214 (expert-pruned 192) vs 1017 Coder on 2x 1080 Ti. Dino OK'd pausing Qwen4 for this (2026-12-15).
# usage: run1214.sh [phases...]   phases: s1017 q1017 q1214 s1214 s1214d l1214 l1214d ppl   (default: all but ppl)
set -u
R=~/engines/dsv41-1214-results; mkdir -p $R/logs $R/quality
W=~/engines/strata-dsv41; X=$W/build-dsv41-sm61/strata-dsv41
P17=$W/pack-coder; P14=$W/pack-1214
M17=~/models/dsv41-coder/DeepSeek-V4.1-Flash-1017-GSQ-RCO-Coder-IQ2_XXS-00001-of-00006.gguf
M14=$(ls ~/models/dsv41-1214/pruned-192/*-00001-of-*.gguf)
DS=~/models/dsv41-1214/dspark-DeepSeek-V4.1-Flash-1214-Q8_0.gguf
LB=~/llama.cpp-1215/build/bin
PY=$HOME/engines/strata-venv/bin/python
CU="$HOME/cuda-12.9/targets/x86_64-linux/lib:$HOME/cuda-12.9/lib64"
LNCH="python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:02:00.0"
SX="--cpu-threads 7 --ssd-cache 34"
FILT='planned|^\s+(mount|write_file|inherited|mkdir|/tmp)|^(Mode|Staging)'
PH="${*:-s1017 q1017 q1214 s1214 s1214d l1214 l1214d}"
has() { [[ " $PH " == *" $1 "* ]]; }
ts() { date +%H:%M:%S; }

state_dump() {   # on a timeout: what the GPUs and processes look like, before anything else is touched
  { echo "== $(date) state after timeout in $1"; ps -eo pid,stat,etime,comm,args | awk '$4 ~ /strata|llama|python/'
    lsmod | awk '$1 ~ /nvidia/'; sudo dmesg | tail -40; free -g; } >> $R/logs/wedge-state.log 2>&1
}

bench-gpu take claude "dsv41 1214 test round 2" || exit 1
trap 'bench-gpu free --resume' EXIT
echo "== $(ts) start, phases: $PH"; free -g | sed -n 2p

strata_speed() {   # label pack extra
  echo "== $(ts) strata speed $1"
  cd $W && sudo env LD_LIBRARY_PATH=$CU EXTRA="$SX $3" $LNCH --user 1000:1000 -- timeout 1500 $PY speed.py $X $2 0,1 > $R/logs/strata-speed-$1.log 2>&1
  rc=$?; [ $rc = 124 ] && state_dump "strata speed $1"
  grep -E "^(prompt tokens|prompt:|decode:|dspark|decode per token|store:|wall s)" $R/logs/strata-speed-$1.log | cut -c1-260
  echo "   rc $rc"
}
strata_quality() {   # label pack
  echo "== $(ts) strata quality $1"
  cd $W && sudo env LD_LIBRARY_PATH=$CU EXTRA="$SX --dspark none" $LNCH --user 1000:1000 -- timeout 2400 $PY $R/quality.py $X $2 0,1 $R/quality $1 2>&1 | grep -vE "$FILT"
  rc=${PIPESTATUS[0]}; [ $rc = 124 ] && state_dump "strata quality $1"; echo "   rc $rc"
}
SPEED_PROMPT=$($PY - <<'EOF'
body = ("Explain, step by step, how a CPU executes an instruction: fetch, decode, execute, memory access and write-back. "
        "Cover pipelining, branch prediction, caches and out-of-order execution, with one concrete example for each. ") * 8
import json; print(json.dumps({"prompt": "<｜begin▁of▁sentence｜><｜User｜>" + body + "<｜Assistant｜></think>",
  "n_predict": 200, "temperature": 0, "cache_prompt": False, "stream": False}))
EOF
)
llama_run() {   # label extra-args...
  local label=$1; shift
  echo "== $(ts) llama.cpp $label: $*"
  sudo env GGML_CUDA_DISABLE_FUSION=1 LD_LIBRARY_PATH=$LB:$CU $LNCH -- timeout 2400 $LB/llama-server -m $M14 -ngl 99 -ts 1,1 -c 4096 -ub 256 -fa on -t 7 -np 1 \
       --host 127.0.0.1 --port 8099 --no-webui "$@" > $R/logs/llama-$label.log 2>&1 &
  local up=0
  for i in $(seq 1 180); do
    sleep 5
    curl -s -m 3 127.0.0.1:8099/health | grep -q '"ok"' && { up=1; break; }
    ps -eo comm | awk '$1=="llama-server"{f=1} END{exit !f}' || break
  done
  if [ $up = 1 ]; then
    echo "   loaded at $(ts)"
    curl -s -m 1500 127.0.0.1:8099/completion -H 'Content-Type: application/json' -d "$SPEED_PROMPT" > $R/logs/llama-$label.json
    [ $? = 28 ] && state_dump "llama $label request"
    $PY -c "
import json,sys; d=json.load(open('$R/logs/llama-$label.json')); t=d.get('timings',{})
print('   prompt %d tok at %.2f tok/s | decode %d tok at %.2f tok/s | drafts offered %s accepted %s' % (t.get('prompt_n',0), t.get('prompt_per_second',0), t.get('predicted_n',0), t.get('predicted_per_second',0), t.get('draft_n','-'), t.get('draft_n_accepted','-')))
print('   text:', repr(d.get('content','')[:200]))" 2>&1
  else
    echo "   server did not come up; log tail:"; grep -vE "$FILT" $R/logs/llama-$label.log | tail -8
  fi
  sudo kill -INT $(ps -eo pid,comm | awk '$2=="llama-server"{print $1}') 2>/dev/null
  for i in $(seq 1 30); do ps -eo comm | awk '$1=="llama-server"{f=1} END{exit !f}' || break; sleep 2; done
  if ps -eo comm | awk '$1=="llama-server"{f=1} END{exit !f}'; then state_dump "llama $label shutdown"; sudo kill -9 $(ps -eo pid,comm | awk '$2=="llama-server"{print $1}'); sleep 5; fi
}

has s1017 && strata_speed 1017 $P17 ""
has q1017 && strata_quality 1017 $P17
has q1214 && strata_quality 1214 $P14
has s1214 && strata_speed 1214 $P14 ""
has s1214d && strata_speed 1214-dspark $P14 "--dspark on"
has l1214 && llama_run 1214-nodraft -ncmoe 38
has l1214d && llama_run 1214-dspark -ncmoe 38 -md $DS --spec-type draft-dspark --spec-draft-n-max 3
if has ppl; then
  for m in 1017:$M17 1214:$M14; do
    echo "== $(ts) perplexity ${m%%:*}"
    sudo env GGML_CUDA_DISABLE_FUSION=1 LD_LIBRARY_PATH=$LB:$CU $LNCH -- timeout 1800 $LB/llama-perplexity -m ${m#*:} -ngl 99 -ncmoe 38 -ts 1,1 -c 512 -b 512 -ub 256 -fa on -t 7 --chunks 8 -f $R/ppl-text.py > $R/logs/ppl-${m%%:*}.log 2>&1
    grep -E "Final estimate|\[[0-9]+\]" $R/logs/ppl-${m%%:*}.log | tail -3
  done
fi
echo "== $(ts) done"; free -g | sed -n 2p
