#!/bin/bash
# c3-serve.sh start CTX [extra llama-server args...] | stop  -- Cascade-3 Q4_K_M, llama.cpp 79513e8 CUDA, both cards, port 8097
# config via env: NCMOE TS UB (final values set in README)
M=$HOME/models/cascade3/Nemotron-Labs-Cascade-3-30B-A3B-Q4_K_M.gguf
W=$HOME/work/c3q
case "$1" in
start)
  CTX=${2:-131072}; shift 2
  nohup $W/harness/llama-server-ns -m $M -lm none -ngl 99 -ncmoe ${NCMOE:-4} -ts ${TS:-1,1} -c $CTX -b ${UB:-2048} -ub ${UB:-2048} -fa on \
    -t 7 -np 1 -fit off -lv 4 --cache-ram 0 --jinja --port 8097 --host 127.0.0.1 --no-webui "$@" > ${LOG:-$W/runs/server.log} 2>&1 &
  for i in $(seq 1 400); do curl -sf -m 3 http://127.0.0.1:8097/health 2>/dev/null | grep -q ok && { echo READY after ${i}x2s; exit 0; }; sleep 2; done; echo TIMEOUT; tail -20 ${LOG:-$W/runs/server.log}; exit 1;;
stop)
  pids=$(ps -eo pid,comm | awk '$2=="llama-server" {print $1}'); [ -n "$pids" ] && sudo -n kill -TERM $pids
  for i in $(seq 1 60); do ps -eo comm | awk '$1=="llama-server"' | grep -q . || exit 0; sleep 1; done
  pids=$(ps -eo pid,comm | awk '$2=="llama-server" {print $1}'); [ -n "$pids" ] && sudo -n kill -KILL $pids; exit 0;;
esac
