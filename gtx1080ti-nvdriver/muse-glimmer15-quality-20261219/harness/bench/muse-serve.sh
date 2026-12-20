#!/bin/bash
M=${MODEL:-$HOME/models/muse-glimmer15/gguf/Muse-Glimmer-1.5-30B-v2-Q8attn-IQ4NL.gguf}
W=$HOME/work/museq
case "$1" in
start)
  CTX=${2:-131072}; shift 2
  nohup $W/harness/bench/llama-server-ns -m "$M" -ngl 99 -sm ${SM:-tensor} -ts ${TS:-1,1} -c $CTX -b ${B:-1024} -ub ${UB:-1024} -fa on \
    -t 7 -np 1 -fit off -lv 4 --cache-ram 0 --jinja --port 8097 --host 127.0.0.1 --no-webui "$@" > ${LOG:-$W/logs/server.log} 2>&1 &
  sleep 2
  for i in $(seq 1 120); do
    curl -sf -m 2 http://127.0.0.1:8097/health 2>/dev/null | grep -q ok && { echo READY after ${i}x2s; exit 0; }
    ps -eo comm | grep -Eq "^(llama-server|python3)$" || { echo DIED; tail -20 ${LOG:-$W/logs/server.log}; exit 1; }
    sleep 2
  done
  echo TIMEOUT; tail -20 ${LOG:-$W/logs/server.log}; exit 1;;
stop)
  pids=$(ps -eo pid,comm | awk '$2=="llama-server" {print $1}'); [ -n "$pids" ] && sudo -n kill -TERM $pids
  for i in $(seq 1 30); do ps -eo comm | awk '$1=="llama-server"' | grep -q . || exit 0; sleep 1; done
  pids=$(ps -eo pid,comm | awk '$2=="llama-server" {print $1}'); [ -n "$pids" ] && sudo -n kill -KILL $pids; exit 0;;
esac
