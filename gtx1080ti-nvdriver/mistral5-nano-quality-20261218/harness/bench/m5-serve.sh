#!/bin/bash
# m5-serve.sh start CTX | stop   -- Mistral 5 Nano on Strata (strata-nemochonk sm61), both cards, port 8097
M=$HOME/llama/models/nemochonk-nano/MXFP4_MOE/NemoChonk-Nano-95B-A7B-Preview-MXFP4_MOE-00001-of-00002.gguf
case "$1" in
start)
  CTX=${2:-131072}
  nohup $HOME/work/strata-nano-bench/harness/strata-server-ns -m "$M" -c $CTX --gpus 2 --split 20 -ub 512 \
    --cpu-threads 7 --vram-reserve-gb 0.5 --promote 3 --host 127.0.0.1 --port 8097 > ${3:-$HOME/work/m5q/runs/server.log} 2>&1 &
  for i in $(seq 1 300); do curl -sf -m 3 http://127.0.0.1:8097/health 2>/dev/null | grep -q ok && { echo READY after ${i}x2s; exit 0; }; sleep 2; done; echo TIMEOUT; exit 1;;
stop)
  pids=$(ps -eo pid,comm | awk "\$2 ~ /^strata-nemochon/ {print \$1}"); [ -n "$pids" ] && sudo -n kill -TERM $pids
  for i in $(seq 1 40); do ps -eo comm | awk "\$1 ~ /^strata-nemochon/" | grep -q . || exit 0; sleep 1; done
  pids=$(ps -eo pid,comm | awk "\$2 ~ /^strata-nemochon/ {print \$1}"); [ -n "$pids" ] && sudo -n kill -KILL $pids; exit 0;;
esac
