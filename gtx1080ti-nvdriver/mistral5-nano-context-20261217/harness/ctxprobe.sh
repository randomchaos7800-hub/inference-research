#!/bin/bash
# ctxprobe.sh TAG CTX NCMOE TS UB CTK CTV [extra...] : load once at -c CTX, one 64-token completion, stop.
# Log: runs/ladder/TAG.log; one summary line appended to runs/ladder.tsv
TAG=$1 CTX=$2 NC=$3 TS=$4 UB=$5 CTK=$6 CTV=$7; shift 7
W=~/work/nano-ctx; L=$W/runs/ladder/$TAG.log; mkdir -p $W/runs/ladder
M=~/llama/models/nemochonk-nano/MXFP4_MOE/NemoChonk-Nano-95B-A7B-Preview-MXFP4_MOE-00001-of-00002.gguf
$W/harness/llama-server-ns -m $M -lm none -ngl 99 -ncmoe $NC -ts $TS -c $CTX -b 2048 -ub $UB -fa on \
  -ctk $CTK -ctv $CTV -t 7 -np 1 -fit off -lv 4 --cache-ram 0 --port 8097 --host 127.0.0.1 --no-webui "$@" > $L 2>&1 &
P=$!
minavail=999999; status=fail; dec=-
for i in $(seq 1 400); do
  a=$(free -m | awk '/^Mem:/{print $7}'); [ $a -lt $minavail ] && minavail=$a
  if [ $a -lt 3000 ]; then echo "RAM LOW ($a MiB available), killing"; status=ram-abort; break; fi
  curl -sf http://127.0.0.1:8097/health >/dev/null && { status=ok; break; }
  kill -0 $P 2>/dev/null || { status=fail; break; }
  sleep 1
done
if [ $status = ok ]; then
  dec=$(curl -s http://127.0.0.1:8097/completion -d '{"prompt":"The capital of France is","n_predict":64,"temperature":0,"ignore_eos":true}' | python3 -I -c 'import sys,json; r=json.load(sys.stdin); print(round(r["timings"]["predicted_per_second"],2))')
  a=$(free -m | awk '/^Mem:/{print $7}'); [ $a -lt $minavail ] && minavail=$a
fi
used=$(free -m | awk '/^Mem:/{print $3}')
kill -TERM $P 2>/dev/null; wait $P 2>/dev/null
for k in $(seq 1 30); do ps -eo pid,comm | awk '$2=="llama-server"{f=1} END{exit !f}' || break; sleep 1; done
err=$(grep -m1 -E "out of memory|cudaMalloc failed|failed to allocate|error|ERROR" $L | cut -c1-200)
c0=$(grep -m1 "CUDA0 (GTX" $L | tr -s ' ' | cut -d'|' -f3-); c1=$(grep -m1 "CUDA1 (GTX" $L | tr -s ' ' | cut -d'|' -f3-)
kv=$(grep "llama_kv_cache: size" $L | sed 's/.*size = *//' | tr '\n' ';')
cb=$(grep "compute buffer size" $L | sed 's/.*sched_reserve: *//' | tr -s ' ' | tr '\n' ';')
printf "%s\t%s\t%s\tc=%s nc=%s ts=%s ub=%s k=%s v=%s %s\tdec=%s\tminavail=%s usedMiB=%s\tC0:%s\tC1:%s\tKV:%s\tCB:%s\tERR:%s\n" \
  "$(date +%T)" "$TAG" "$status" $CTX $NC $TS $UB $CTK $CTV "$*" "$dec" $minavail $used "$c0" "$c1" "$kv" "$cb" "$err" | tee -a $W/runs/ladder.tsv
