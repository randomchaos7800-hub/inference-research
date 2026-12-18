#!/bin/bash
# q4-serve.sh start|stop -- production Qwen4 (Strata v0.2.28, cfg-serve-qwen4.json, card 1, 128K ctx, int8 KV, MTP) exactly as llama-qwen4-start launches it, on 127.0.0.1:8099 with no API key
case "$1" in
start)
  cd ~/engines/strata/terminal
  export PYTHONNOUSERSITE=1 HOME=~
  nohup setsid sudo -n /usr/bin/python3 ~/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:02:00.0 --user 1000:1000 -- \
    ~/engines/strata-venv/bin/python -m serve.server --engine strata --config ~/engines/cfg-serve-qwen4.json --host 127.0.0.1 --port 8099 --no-api-key --offline > ${2:-$HOME/work/m5q/runs/q4server.log} 2>&1 < /dev/null &
  for i in $(seq 1 300); do curl -sf -m 3 http://127.0.0.1:8099/health 2>/dev/null | grep -q "\"loaded\": true" && { echo READY after ${i}x2s; exit 0; }; sleep 2; done; echo TIMEOUT; exit 1;;
stop)
  pid=$(ps -eo pid,args | awk "/serve.server --engine strata/ && /8099/ && !/awk/ && !/sudo/ {print \$1}" | head -1)
  ps -eo pid,args | awk "/serve.server --engine strata/ && /8099/ && !/awk/ {print \$1}" | xargs -r sudo -n kill -TERM
  for i in $(seq 1 60); do ps -eo args | awk "/serve.server --engine strata/ && /8099/ && !/awk/" | grep -q . || exit 0; sleep 1; done
  ps -eo pid,args | awk "/serve.server --engine strata/ && /8099/ && !/awk/ {print \$1}" | xargs -r sudo -n kill -KILL; exit 0;;
esac
