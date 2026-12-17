#!/bin/bash
# probe.sh LABEL MODEL CTX "flags..."  -> start server, wait for health or exit, dump buffer lines + nvidia-smi, stop it
L=$1; M=$2; C=$3; F=$4
D=~/work/nauta-sweep/runs/probes; mkdir -p $D
~/work/nauta-sweep/harness/llama-server-ns -m $M --host 127.0.0.1 --port 8097 -c $C $F > $D/$L.log 2>&1 &
P=$!
st=fail
for i in $(seq 1 150); do
  kill -0 $P 2>/dev/null || { st=exited; break; }
  curl -s -m 3 127.0.0.1:8097/health | grep -q '"ok"' && { st=ok; break; }
  sleep 2
done
echo "== $L: $st"
if [ $st = ok ]; then
  sudo -n python3 ~/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:02:00.0 -- nvidia-smi --query-gpu=index,memory.used,memory.total --format=csv,noheader 2>&1 | grep -v planned | tail -3
  kill -TERM $P; wait $P
fi
grep -aE "CUDA[01] (model|KV|compute) buffer|out of memory|failed to allocate|error" $D/$L.log | grep -v planned | head -12
grep -aA6 "memory breakdown" $D/$L.log | head -8
ps -eo pid,comm,args | awk '$2=="llama-server"'
