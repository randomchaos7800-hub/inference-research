#!/bin/bash
# probe.sh NCMOE TS UB [extra...] : load once, one 64-token completion, stop; log in runs/probes/
NC=$1 TS=$2 UB=$3; shift 3
M=~/llama/models/nemochonk-nano/MXFP4_MOE/NemoChonk-Nano-95B-A7B-Preview-MXFP4_MOE-00001-of-00002.gguf
L=~/work/nano-bench/runs/probes/nc$NC-ts${TS/,/-}-ub$UB.log
~/work/nano-bench/harness/llama-server-ns -m $M -lm none -ngl 99 -ncmoe $NC -ts $TS -c 4096 -b 2048 -ub $UB -fa on -t 7 -np 1 -fit off -lv 4 --port 8097 --host 127.0.0.1 --no-webui "$@" > $L 2>&1 &
P=$!
for i in $(seq 1 300); do
  curl -sf http://127.0.0.1:8097/health >/dev/null && break
  kill -0 $P 2>/dev/null || { echo "EXITED during load"; tail -5 $L; exit 1; }
  sleep 2
done
echo "loaded after ~$((i*2))s"
curl -s http://127.0.0.1:8097/completion -d '{"prompt":"The capital of France is","n_predict":64,"temperature":0}' | python3 -c 'import sys,json; r=json.load(sys.stdin); print(repr(r["content"][:200])); print(r["timings"])'
free -m | sed -n 2p
kill -TERM $P; wait $P
grep -E "CUDA[01] \(|Host|out of memory|error" $L | tail -8
