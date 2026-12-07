#!/bin/bash
# usage: srv.sh NAME CTX NCMOE [extra args...]
N=$1; C=$2; K=$3; shift 3
cd ~/q4logs
MD=~/llama/models/qwen4/UD-IQ4_NL/Qwen4-35B-A3B-UD-IQ4_NL-00001-of-00002.gguf
nohup ~/q4run.sh server -m $MD -c $C -ngl 99 --n-cpu-moe $K -fa on -t 8 --host 127.0.0.1 --port 8099 --parallel 1 --no-webui "$@" > ~/q4logs/$N.log 2>&1 &
for i in $(seq 1 120); do
  if curl -s localhost:8099/health | grep -q ok; then echo READY; exit 0; fi
  if ! pgrep -f "[a]pp/llama server" >/dev/null; then echo DIED; exit 1; fi
  sleep 3
done; echo TIMEOUT
