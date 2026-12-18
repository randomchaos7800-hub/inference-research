#!/bin/bash
# serve.sh TAG CTX NCMOE TS UB CTK CTV [extra...] : start llama-server for fills (stays up); log runs/fills/TAG.server.log
TAG=$1 CTX=$2 NC=$3 TS=$4 UB=$5 CTK=$6 CTV=$7; shift 7
W=~/work/nano-ctx; mkdir -p $W/runs/fills; L=$W/runs/fills/$TAG.server.log
M=~/llama/models/nemochonk-nano/MXFP4_MOE/NemoChonk-Nano-95B-A7B-Preview-MXFP4_MOE-00001-of-00002.gguf
nohup $W/harness/llama-server-ns -m $M -lm none -ngl 99 -ncmoe $NC -ts $TS -c $CTX -b 2048 -ub $UB -fa on \
  -ctk $CTK -ctv $CTV -t 7 -np 1 -fit off -lv 4 --cache-ram 0 --port 8097 --host 127.0.0.1 --no-webui "$@" > $L 2>&1 &
for i in $(seq 1 120); do curl -sf http://127.0.0.1:8097/health >/dev/null && { echo "up after ${i}x2s"; exit 0; }; sleep 2; done
echo "NOT UP"; tail -5 $L; exit 1
