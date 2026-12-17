#!/bin/bash
# Full sweep. GPUs already taken with `bench-gpu take`; released by hand after.
set -u
H=~/work/nauta-sweep/harness; K=~/work/nauta-sweep/upstream/nauta_kit.py; R=~/work/nauta-sweep/runs
Q=~/llama/models/qwen4/UD-IQ4_NL/Qwen4-35B-A3B-UD-IQ4_NL-00001-of-00002.gguf
C=~/models/qwen3-coder-next/Qwen_Qwen3-Coder-Next-Q4_K_M.gguf
COMMON="-lm none -ngl 99 -b 2048 -fa on -t 7 -np 1 -fit off -lv 4"
cd $R
echo "== $(date -Is) qwen4 ncmoe12 ts3,2 ctx16384 depth8000, 3 rounds"
python3 -I $H/sweep.py --kit $K --server $H/llama-server-ns --model $Q --ctx 16384 --depths 8000 \
  --extra="$COMMON -ncmoe 12 -ts 3,2" --out $R/qwen4-nc12/result.json --yes --skip-model-hash --agent "Claude Code"
echo "== $(date -Is) coder-next ncmoe34 ts41,7 ctx4096 depth3000, 3 rounds"
python3 -I $H/sweep.py --kit $K --server $H/llama-server-ns --model $C --ctx 4096 --depths 3000 \
  --extra="$COMMON -ncmoe 34 -ts 41,7" --out $R/coder-nc34/result.json --yes --skip-model-hash --agent "Claude Code"
echo "== $(date -Is) coder-next ncmoe31 ts39,9 (serve.sh config) ctx4096 depth3000, 1 round"
python3 -I $H/sweep.py --kit $K --rounds 1 --server $H/llama-server-ns --model $C --ctx 4096 --depths 3000 \
  --extra="$COMMON -ncmoe 31 -ts 39,9" --out $R/coder-nc31/result.json --yes --skip-model-hash --agent "Claude Code"
echo "== $(date -Is) done"; ps -eo pid,comm,args | awk '$2=="llama-server"'
