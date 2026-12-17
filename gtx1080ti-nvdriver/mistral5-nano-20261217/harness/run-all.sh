#!/bin/bash
# GPUs already taken with `bench-gpu take`; released by hand after.
set -u
H=~/work/nano-bench/harness; K=~/work/nauta-sweep/upstream/nauta_kit.py; R=~/work/nano-bench/runs
M=~/llama/models/nemochonk-nano/MXFP4_MOE/NemoChonk-Nano-95B-A7B-Preview-MXFP4_MOE-00001-of-00002.gguf
COMMON="-lm none -ngl 99 -ts 30,10 -b 2048 -fa on -t 7 -np 1 -fit off -lv 4"
cd $R
echo "== $(date -Is) nemochonk-nano MXFP4_MOE ts30,10 ctx4096 depth3000, 3 arms x 3 rounds"
python3 -I $H/rounds.py --kit $K --server $H/llama-server-ns --model $M --ctx 4096 --depths 3000 \
  --extra="$COMMON" --out $R/nano/result.json --yes --skip-model-hash --agent "Claude Code"
echo "== $(date -Is) done"; ps -eo pid,comm,args | awk '$2=="llama-server"'
