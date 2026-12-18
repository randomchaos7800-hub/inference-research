#!/bin/bash
set -euo pipefail
DEV=$HOME/work/strata-nano-dev
W=$HOME/work/strata-nano-bench
H=$W/harness
R=$W/runs
K=$HOME/work/nauta-sweep/upstream/nauta_kit.py
M=$HOME/llama/models/nemochonk-nano/MXFP4_MOE/NemoChonk-Nano-95B-A7B-Preview-MXFP4_MOE-00001-of-00002.gguf
LLAMA_BIN=$HOME/llama.cpp-nemochonk/build/bin/llama-server
LLAMA_CU="$HOME/llama.cpp-nemochonk/build/bin:$HOME/cuda-12.9/targets/x86_64-linux/lib:$HOME/cuda-12.9/lib64"
CORPUS=$HOME/work/nano-ctx/runs/corpus.txt
FILL=$HOME/work/nano-ctx/harness/fill.py
PORT32=8097
SRV_PID=""
TOOK_GPU=0

stop_all() {
  local pids
  pids=$(ps -eo pid,comm | awk '$2=="llama-server" || $2 ~ /^strata-nemochon/ {print $1}')
  [[ -n "$pids" ]] && sudo -n kill -TERM $pids 2>/dev/null || true
  [[ -n "$SRV_PID" ]] && sudo -n kill -TERM "$SRV_PID" 2>/dev/null || true
  for _ in $(seq 1 30); do
    pids=$(ps -eo pid,comm | awk '$2=="llama-server" || $2 ~ /^strata-nemochon/ {print $1}')
    [[ -z "$pids" ]] && break
    sleep 1
  done
  pids=$(ps -eo pid,comm | awk '$2=="llama-server" || $2 ~ /^strata-nemochon/ {print $1}')
  [[ -n "$pids" ]] && sudo -n kill -KILL $pids 2>/dev/null || true
  [[ -n "$SRV_PID" ]] && wait "$SRV_PID" 2>/dev/null || true
  SRV_PID=""
}

cleanup() {
  stop_all
  if [[ "$TOOK_GPU" -eq 1 ]]; then
    echo "WINDOW5_FREE $(date -Is)" | tee -a "$DEV/downtime.log"
    "$HOME/bin/bench-gpu" free --resume || true
    for _ in $(seq 1 90); do
      HCHK=$(curl -sS -m 3 http://<lan-ip>:8040/health 2>/dev/null || true)
      if echo "$HCHK" | grep -q "\"loaded\": true"; then
        echo "WINDOW5_HEALTH_OK $(date -Is) $HCHK" | tee -a "$DEV/downtime.log"
        break
      fi
      sleep 2
    done
  fi
}
trap cleanup EXIT

wait_port() {
  local port="$1" label="$2"
  for _ in $(seq 1 180); do
    if ! kill -0 "$SRV_PID" 2>/dev/null; then
      echo "ERROR: $label exited prematurely!" >&2
      return 1
    fi
    if curl -sS -m 3 "http://127.0.0.1:$port/health" 2>/dev/null | grep -q "\"ok\""; then
      echo "READY: $label"
      return 0
    fi
    sleep 2
  done
  echo "ERROR: $label timed out" >&2
  return 1
}

echo "WINDOW5_TAKE $(date -Is)" | tee -a "$DEV/downtime.log"
"$HOME/bin/bench-gpu" take neon "strata-nemochonk DSA33 TF + 4K Nauta sweep + 32K needle fill"
TOOK_GPU=1

echo "=== PART 0: LONG-CONTEXT DSA INDEX-33 TEACHER-FORCED CHECK (2502 tokens) ==="
sudo -n env LD_LIBRARY_PATH="$LLAMA_CU" python3 "$HOME/nvdriver/tools/rmapi_namespace_launcher.py" \
  --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 \
  --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:02:00.0 --user 1000:1000 \
  -- "$LLAMA_BIN" -m "$M" --host 127.0.0.1 --port "$PORT32" \
  -c 4096 -ncmoe 28 -ts 30,10 -ub 2048 -lm none -ngl 99 -b 2048 -fa on -t 7 -np 1 -fit off \
  >"$DEV/llama_dsa33_srv.log" 2>&1 &
SRV_PID=$!
wait_port "$PORT32" "llama-dsa33"
python3 "$DEV/check_dsa33.py" llama "$PORT32" "$DEV/llama_ref.json" "$DEV/llama_dsa33.json"
stop_all

"$H/strata-server-ns" -m "$M" -c 4096 --gpus 2 --split 20 -ub 512 \
  --cpu-threads 7 --vram-reserve-gb 0.5 --promote 3 --host 127.0.0.1 --port "$PORT32" \
  >"$DEV/strata_dsa33_srv.log" 2>&1 &
SRV_PID=$!
wait_port "$PORT32" "strata-dsa33"
python3 "$DEV/check_dsa33.py" strata "$PORT32" "$DEV/llama_ref.json" "$DEV/strata_dsa33.json"
stop_all

echo "=== PART A: 4K NAUTA BENCHMARK (3 arms x 3 interleaved rounds, ctx=4096, depth=3000) ==="
COMMON="--gpus 2 --split 20 --cpu-threads 7 --vram-reserve-gb 0.5 --promote 3"
rm -rf "$R/strata4k"
mkdir -p "$R/strata4k"
python3 -I "$H/rounds-strata.py" --kit "$K" --server "$H/strata-server-ns" \
  --model "$M" --ctx 4096 --depths 3000 --load-timeout 600 \
  --extra="$COMMON" --out "$R/strata4k/result.json" --yes --skip-model-hash --agent "none" \
  2>&1 | tee "$R/strata4k/run-all.log" || true
stop_all

echo "=== PART B: 32K NEEDLE FILL (exact fill.py, depth=32768, needle amber-falcon-1863) ==="
rm -rf "$R/fill32k"
mkdir -p "$R/fill32k"
"$H/strata-server-ns" -m "$M" -c 32768 --gpus 2 --split 20 -ub 512 \
  --cpu-threads 7 --vram-reserve-gb 0.5 --promote 3 --host 127.0.0.1 --port "$PORT32" \
  >"$R/fill32k/strata-32k.server.log" 2>&1 &
SRV_PID=$!
wait_port "$PORT32" "strata-nemochonk-32k"
free -m | tee "$R/fill32k/free-before-fill.txt"
python3 "$FILL" --port "$PORT32" --corpus "$CORPUS" --depths 32768 \
  --out "$R/fill32k/strata-32k.jsonl" --tag "strata-sm61-p2-ub512-32k" \
  2>&1 | tee "$R/fill32k/fill.log"
free -m | tee "$R/fill32k/free-after-fill.txt"
stop_all

echo "=== PART C: CHECK DISK ==="
df -h /
echo "=== WINDOW 5 BENCH COMPLETE ==="
