#!/bin/bash
set -euo pipefail
DEV=$HOME/work/strata-nano-dev
BIN=$HOME/engines/strata-nano/build-sm61
MODEL=$HOME/llama/models/nemochonk-nano/MXFP4_MOE/NemoChonk-Nano-95B-A7B-Preview-MXFP4_MOE-00001-of-00002.gguf
MODEL_DIR=$HOME/llama/models/nemochonk-nano/MXFP4_MOE
LLAMA_BIN=$HOME/llama.cpp-nemochonk/build/bin/llama-server
LLAMA_CU="$HOME/llama.cpp-nemochonk/build/bin:$HOME/cuda-12.9/targets/x86_64-linux/lib:$HOME/cuda-12.9/lib64"
PORT=8098
SRV_PID=""
TOOK_GPU=0

stop_srv() {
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
  stop_srv
  if [[ "$TOOK_GPU" -eq 1 ]]; then
    echo "WINDOW4_FREE $(date -Is)" | tee -a "$DEV/downtime.log"
    "$HOME/bin/bench-gpu" free --resume || true
    for _ in $(seq 1 90); do
      H=$(curl -sS -m 3 http://<lan-ip>:8040/health 2>/dev/null || true)
      if echo "$H" | grep -q "\"loaded\": true"; then
        echo "WINDOW4_HEALTH_OK $(date -Is) $H" | tee -a "$DEV/downtime.log"
        break
      fi
      sleep 2
    done
  fi
}
trap cleanup EXIT

wait_health() {
  local label="$1"
  for _ in $(seq 1 180); do
    if ! kill -0 "$SRV_PID" 2>/dev/null; then
      echo "ERROR: $label exited prematurely!" >&2
      return 1
    fi
    if curl -sS -m 3 "http://127.0.0.1:$PORT/health" 2>/dev/null | grep -q "\"ok\""; then
      echo "READY: $label"
      return 0
    fi
    sleep 2
  done
  echo "ERROR: $label timed out waiting for /health" >&2
  return 1
}

echo "WINDOW4_TAKE $(date -Is)" | tee -a "$DEV/downtime.log"
"$HOME/bin/bench-gpu" take neon "strata-nemochonk final clean-build parity"
TOOK_GPU=1

echo "=== 1. UNIT TEST ON FINAL BUILD (FP32-SIMT & FP16-SIMT) ==="
"$DEV/strata-ns" "$BIN/nc_unit_test" 2>&1 | tee "$DEV/unit_test_final_fp32.log"
STRATA_NC_PREFILL_FP16=1 "$DEV/strata-ns" "$BIN/nc_unit_test" 2>&1 | tee "$DEV/unit_test_final_fp16.log"

echo "=== 2. LLAMA.CPP TEACHER-FORCED CAPTURE ==="
sudo -n env LD_LIBRARY_PATH="$LLAMA_CU" python3 "$HOME/nvdriver/tools/rmapi_namespace_launcher.py" \
  --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 \
  --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:02:00.0 --user 1000:1000 \
  -- "$LLAMA_BIN" -m "$MODEL" --host 127.0.0.1 --port "$PORT" \
  -c 4096 -ncmoe 28 -ts 30,10 -ub 2048 -lm none -ngl 99 -b 2048 -fa on -t 7 -np 1 -fit off \
  >"$DEV/llama_tf_srv.log" 2>&1 &
SRV_PID=$!
wait_health "llama-server-tf"
python3 "$DEV/capture_tf_llama.py" "$PORT" "$DEV/llama_ref.json" "$DEV/llama_tf_ref.json"
stop_srv

echo "=== 3. STRATA-NEMOCHONK FINAL BUILD VERIFICATION ==="
"$DEV/strata-ns" "$BIN/strata-nemochonk" --model "$MODEL_DIR" --gpus 2 --ctx 4096 --chunk 512 \
  --cpu-threads 7 --vram-reserve-gb 0.5 --host 127.0.0.1 --port "$PORT" \
  >"$DEV/strata_final_srv.log" 2>&1 &
SRV_PID=$!
wait_health "strata-nemochonk-final"
python3 "$DEV/verify_final_parity.py" "$PORT" "$DEV/llama_ref.json" "$DEV/llama_tf_ref.json" "$DEV/strata_final_parity.json"
stop_srv

echo "=== WINDOW 4 COMPLETE ==="
