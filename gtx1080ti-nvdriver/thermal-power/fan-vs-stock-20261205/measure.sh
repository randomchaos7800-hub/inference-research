#!/bin/bash
# Fan comparison: nvidia_rs (gp10x_fan_pmu=1) vs stock nvidia.ko on the bench 1080 Ti.
# Measurement only. Always returns the machine to production nvidia_rs.
set -u
LOGDIR="$HOME/nvdriver-logs/fan-vs-stock-20261205"
mkdir -p "$LOGDIR"
exec 9>"$LOGDIR/run.lock"
if ! flock -n 9; then
  echo "FAILED: measurement already running" | tee "$LOGDIR/state"
  exit 1
fi

EXPECTED_SRCVERSION="5B97E60C2AC0AF2B66EAAD9"
BDF="0000:01:00.0"
MODEL="$HOME/llama/models/qwen4/UD-IQ4_NL/Qwen4-35B-A3B-UD-IQ4_NL-00001-of-00002.gguf"
LLAMA_BIN="$HOME/llama.cpp-src/build/bin/llama-server"
LAUNCHER="$HOME/nvdriver/tools/rmapi_namespace_launcher.py"
LIBPATH="$HOME/llama.cpp-src/build/bin:$HOME/cuda-12.9/targets/x86_64-linux/lib:$HOME/cuda-12.9/lib64:/home/dino/llama/libs"
SUCCESS=0
PHASE=init
SERVER_PID=""

log() {
  echo "$(date -Is) PHASE=$PHASE $*" | tee -a "$LOGDIR/run.log"
}
beat() {
  local now
  now=$(date -Is)
  echo "$now $PHASE $*" > "$LOGDIR/heartbeat"
  echo "PHASE=$PHASE $now $*" > "$LOGDIR/state"
}
problem() {
  echo "$(date -Is) $*" | tee -a "$LOGDIR/problems.txt" >> "$LOGDIR/run.log"
}

mark() {
  local name=$1
  local ts
  ts=$(date +%s.%N)
  echo "$name $ts" | tee -a "$LOGDIR/${RUN_TAG}-markers.txt"
  log "MARK $name $ts"
}

stop_samplers() {
  if [[ -f "$LOGDIR/sampler.pids" ]]; then
    local pid
    while read -r pid; do
      [[ -z "$pid" ]] && continue
      kill -TERM -- "-$pid" 2>/dev/null || kill -TERM "$pid" 2>/dev/null || true
    done < "$LOGDIR/sampler.pids"
    sleep 1
    while read -r pid; do
      [[ -z "$pid" ]] && continue
      kill -KILL -- "-$pid" 2>/dev/null || kill -KILL "$pid" 2>/dev/null || true
    done < "$LOGDIR/sampler.pids"
    : > "$LOGDIR/sampler.pids"
  fi
}

stop_load() {
  if [[ -n "$SERVER_PID" ]]; then
    kill -INT "$SERVER_PID" 2>/dev/null || true
  fi
  if [[ -x "$HOME/stop.sh" ]]; then
    "$HOME/stop.sh" >> "$LOGDIR/run.log" 2>&1 || true
  fi
  if [[ -n "$SERVER_PID" ]]; then
    local i
    for i in 1 2 3 4 5 6 7 8 9 10; do
      kill -0 "$SERVER_PID" 2>/dev/null || break
      sleep 1
    done
    kill -KILL "$SERVER_PID" 2>/dev/null || true
    wait "$SERVER_PID" 2>/dev/null || true
  fi
  SERVER_PID=""
}

ensure_ours() {
  local ver
  if [[ -d /sys/module/nvidia_rs && ! -d /sys/module/nvidia ]]; then
    ver=$(cat /sys/module/nvidia_rs/srcversion 2>/dev/null || echo missing)
    log "nvidia_rs already loaded srcversion=$ver"
    sudo /usr/local/sbin/nvdriver-bind-dev-nodes >> "$LOGDIR/run.log" 2>&1 || problem "bind-dev-nodes failed while nvidia_rs was loaded"
    if [[ "$ver" != "$EXPECTED_SRCVERSION" ]]; then
      problem "srcversion is $ver, expected $EXPECTED_SRCVERSION"
      return 1
    fi
    if [[ "$(cat /sys/module/nvidia_rs/parameters/gp10x_fan_pmu 2>/dev/null || echo x)" != "1" ]]; then
      problem "gp10x_fan_pmu is not 1 after ensure"
      return 1
    fi
    return 0
  fi
  PHASE=restore
  beat "restoring nvidia_rs"
  log "RESTORING production nvidia_rs (stock module present or nvidia_rs absent)"
  stop_load
  stop_samplers
  if [[ -d /sys/module/nvidia || -d /sys/module/nvidia_uvm ]]; then
    sudo rmmod nvidia_uvm nvidia >> "$LOGDIR/run.log" 2>&1 || {
      sudo rmmod nvidia_uvm >> "$LOGDIR/run.log" 2>&1 || true
      sudo rmmod nvidia >> "$LOGDIR/run.log" 2>&1 || true
    }
  fi
  if [[ -d /sys/module/nvidia ]]; then
    problem "stock nvidia.ko still loaded after rmmod"
    lsmod | grep nvidia >> "$LOGDIR/run.log" || true
    return 1
  fi
  sudo /usr/local/sbin/nvdriver-bind-dev-nodes --unbind >> "$LOGDIR/run.log" 2>&1 || true
  sudo rm -f /dev/nvidia* >> "$LOGDIR/run.log" 2>&1 || true
  if ! sudo modprobe nvidia_rs >> "$LOGDIR/run.log" 2>&1; then
    problem "modprobe nvidia_rs failed"
    return 1
  fi
  sudo /usr/local/sbin/nvdriver-bind-dev-nodes >> "$LOGDIR/run.log" 2>&1 || problem "bind after modprobe failed"
  ver=$(cat /sys/module/nvidia_rs/srcversion 2>/dev/null || echo missing)
  log "restored srcversion=$ver fan_pmu=$(cat /sys/module/nvidia_rs/parameters/gp10x_fan_pmu 2>/dev/null || echo missing)"
  if [[ "$ver" != "$EXPECTED_SRCVERSION" ]]; then
    problem "restored srcversion $ver != $EXPECTED_SRCVERSION"
    return 1
  fi
  if [[ -d /sys/module/nvidia ]]; then
    problem "stock nvidia still loaded alongside nvidia_rs"
    return 1
  fi
  if ! sudo timeout 40 python3 "$LAUNCHER" \
      --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0="$BDF" -- \
      nvidia-smi --query-gpu=temperature.gpu,fan.speed --format=csv,noheader \
      > "$LOGDIR/restore-smi.txt" 2>>"$LOGDIR/run.log"; then
    problem "nvidia-smi through the launcher failed after restore"
    return 1
  fi
  log "restore smi: $(tr '\n' ' ' < "$LOGDIR/restore-smi.txt")"
  return 0
}

cleanup() {
  local rc=$?
  trap - EXIT INT TERM
  set +e
  log "CLEANUP rc=$rc success=$SUCCESS"
  stop_load
  stop_samplers
  ensure_ours
  local er=$?
  if [[ "$SUCCESS" -eq 1 && "$er" -eq 0 ]]; then
    echo "DONE $(date -Is) srcversion=$(cat /sys/module/nvidia_rs/srcversion 2>/dev/null)" | tee "$LOGDIR/state" >> "$LOGDIR/run.log"
  else
    echo "FAILED rc=$rc ensure=$er phase=$PHASE $(date -Is)" | tee "$LOGDIR/state" >> "$LOGDIR/run.log"
  fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

smi_ours_once() {
  sudo python3 "$LAUNCHER" \
    --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 \
    --bdf 0="$BDF" -- \
    nvidia-smi "$@"
}

read_temp() {
  local raw
  if [[ -d /sys/module/nvidia_rs ]]; then
    raw=$(smi_ours_once --query-gpu=temperature.gpu --format=csv,noheader 2>>"$LOGDIR/run.log" || true)
  else
    raw=$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader 2>>"$LOGDIR/run.log" || true)
  fi
  raw=${raw//[^0-9.]/}
  echo "$raw"
}

ambient_c() {
  local d n raw
  for d in /sys/class/hwmon/hwmon*; do
    n=$(cat "$d/name" 2>/dev/null || true)
    if [[ "$n" == "acpitz" ]]; then
      raw=$(cat "$d/temp1_input" 2>/dev/null || sudo cat "$d/temp1_input" 2>/dev/null || echo "")
      if [[ -n "$raw" ]]; then
        awk -v m="$raw" 'BEGIN{printf "%.1f", m/1000}'
        return
      fi
    fi
  done
  echo "unknown"
}

start_sampler() {
  local mode=$1
  local hwname=$2
  : > "$LOGDIR/sampler.pids"
  setsid "$LOGDIR/sample-smi.sh" "$mode" "$LOGDIR/${RUN_TAG}-smi.csv" "$LOGDIR/${RUN_TAG}-smi.err" < /dev/null &
  echo $! >> "$LOGDIR/sampler.pids"
  setsid sudo "$LOGDIR/sample-hwmon.sh" "$hwname" "$LOGDIR/${RUN_TAG}-hwmon.csv" < /dev/null \
    > "$LOGDIR/${RUN_TAG}-hwmon.err" 2>&1 &
  echo $! >> "$LOGDIR/sampler.pids"
  sleep 2
  if [[ ! -s "$LOGDIR/${RUN_TAG}-smi.csv" ]]; then
    sleep 3
  fi
  if [[ ! -s "$LOGDIR/${RUN_TAG}-smi.csv" ]]; then
    problem "sampler produced no samples for $mode"
    tail -30 "$LOGDIR/${RUN_TAG}-smi.err" >> "$LOGDIR/run.log" || true
    return 1
  fi
  return 0
}

wait_secs() {
  local seconds=$1
  local label=$2
  local end now
  end=$(date +%s)
  end=$((end + seconds))
  while true; do
    now=$(date +%s)
    if (( now >= end )); then
      break
    fi
    beat "$label remaining=$((end - now))s"
    sleep 15
  done
}

wait_server() {
  local end now code
  end=$(date +%s)
  end=$((end + 900))
  while true; do
    now=$(date +%s)
    if (( now >= end )); then
      problem "llama-server did not become healthy within 900s"
      return 1
    fi
    if [[ -n "$SERVER_PID" ]] && ! kill -0 "$SERVER_PID" 2>/dev/null; then
      problem "llama-server exited during load"
      tail -40 "$LOGDIR/${RUN_TAG}-server.log" >> "$LOGDIR/run.log" || true
      return 1
    fi
    code=$(curl -s -o /dev/null -w "%{http_code}" --max-time 2 "http://127.0.0.1:8099/v1/health" || true)
    if [[ "$code" != "200" ]]; then
      code=$(curl -s -o /dev/null -w "%{http_code}" --max-time 2 "http://127.0.0.1:8099/health" || true)
    fi
    if [[ "$code" == "200" ]]; then
      log "server healthy"
      return 0
    fi
    beat "loading model http=$code"
    sleep 5
  done
}

gen_loop() {
  local end now rem code n=0 fails=0 url payload
  end=$(date +%s)
  end=$((end + 360))
  url="http://127.0.0.1:8099/v1/chat/completions"
  payload="$LOGDIR/gen-payload.json"
  while true; do
    now=$(date +%s)
    if (( now >= end )); then
      break
    fi
    rem=$((end - now))
    (( rem < 1 )) && break
    n=$((n + 1))
    local body codefile
    body=$(mktemp)
    codefile=$(mktemp)
    curl -sS -m "$rem" -o "$body" -w "%{http_code}" \
      "$url" -H 'Content-Type: application/json' --data-binary @"$payload" > "$codefile" &
    local cpid=$! curlrc=0
    while kill -0 "$cpid" 2>/dev/null; do
      now=$(date +%s)
      beat "gen request=$n remaining=$((end - now))s url=$url"
      sleep 15
    done
    wait "$cpid" || curlrc=$?
    code=$(cat "$codefile" 2>/dev/null || echo curl_fail)
    echo "$(date -Is) request=$n http=$code curl=$curlrc url=$url bytes=$(wc -c < "$body" 2>/dev/null || echo 0)" >> "$LOGDIR/${RUN_TAG}-gen.log"
    # curl exit 28 is the 6-minute window cutting off an in-flight generation. That work counts.
    if [[ "$curlrc" -eq 28 ]]; then
      log "generation request $n cut off by the load window"
      rm -f "$body" "$codefile"
      break
    fi
    if [[ "$code" != "200" ]]; then
      fails=$((fails + 1))
      problem "generation http=$code on request $n ($(head -c 300 "$body" 2>/dev/null | tr '\n' ' '))"
      # One-time fallback if this server rejects the chat route. Workload stays max 2000 tokens.
      if [[ "$n" -eq 1 && "$url" == *chat/completions* ]]; then
        url="http://127.0.0.1:8099/v1/completions"
        cat > "$LOGDIR/gen-payload.json" <<'JSON'
{"model":"qwen","prompt":"Write a continuous technical narrative about forced-air heat exchangers, fan laws, boundary layers, and data-center cooling. Do not summarize or conclude. Keep adding sections, worked numerical examples, and failure cases until you hit the token limit.","max_tokens":2000,"temperature":0.7,"stream":false}
JSON
        log "switched generation endpoint to $url"
      elif [[ "$n" -le 2 && "$url" == *v1/completions* ]]; then
        url="http://127.0.0.1:8099/completion"
        cat > "$LOGDIR/gen-payload.json" <<'JSON'
{"prompt":"Write a continuous technical narrative about forced-air heat exchangers, fan laws, boundary layers, and data-center cooling. Do not summarize or conclude. Keep adding sections, worked numerical examples, and failure cases until you hit the token limit.","n_predict":2000,"temperature":0.7,"stream":false}
JSON
        log "switched generation endpoint to $url"
      fi
      if (( fails >= 5 )); then
        rm -f "$body" "$codefile"
        problem "aborting generation after $fails failed requests"
        return 1
      fi
    else
      fails=0
    fi
    rm -f "$body" "$codefile"
  done
  log "generation window done requests_started=$n"
}

run_profile() {
  local mode=$1
  RUN_TAG=$mode
  : > "$LOGDIR/${RUN_TAG}-markers.txt"
  PHASE="${mode}-idle"
  beat "starting profile"
  log "ambient_c=$(ambient_c) mode=$mode"
  if ! start_sampler "$mode" "$([[ "$mode" == ours ]] && echo nvdriver || echo nvidia)"; then
    return 1
  fi
  mark IDLE_START
  wait_secs 120 "idle"
  PHASE="${mode}-load"
  beat "starting llama-server"
  mark SERVER_START
  if [[ "$mode" == ours ]]; then
    "$HOME/crun.sh" build server \
      -m "$MODEL" -ngl 99 -fa on --host 127.0.0.1 --port 8099 --parallel 1 --no-webui \
      -ctk q8_0 -ctv q8_0 -t 7 -c 32768 --n-cpu-moe 24 \
      > "$LOGDIR/${RUN_TAG}-server.log" 2>&1 &
  else
    env LD_LIBRARY_PATH="$LIBPATH" "$LLAMA_BIN" \
      -m "$MODEL" -ngl 99 -fa on --host 127.0.0.1 --port 8099 --parallel 1 --no-webui \
      -ctk q8_0 -ctv q8_0 -t 7 -c 32768 --n-cpu-moe 24 \
      > "$LOGDIR/${RUN_TAG}-server.log" 2>&1 &
  fi
  SERVER_PID=$!
  echo "$SERVER_PID" > "$LOGDIR/${RUN_TAG}-server.pid"
  log "server pid=$SERVER_PID"
  if ! wait_server; then
    stop_load
    stop_samplers
    return 1
  fi
  PHASE="${mode}-gen"
  mark GEN_START
  if ! gen_loop; then
    stop_load
    stop_samplers
    return 1
  fi
  mark GEN_END
  PHASE="${mode}-cooldown"
  beat "stopping server"
  stop_load
  wait_secs 360 "cooldown"
  mark COOLDOWN_END
  stop_samplers
  log "profile $mode finished lines=$(wc -l < "$LOGDIR/${RUN_TAG}-smi.csv")"
  return 0
}

wait_temp_near() {
  local target=$1
  local end now raw t delta
  end=$(date +%s)
  end=$((end + 2400))
  PHASE=wait-temp
  while true; do
    now=$(date +%s)
    raw=$(read_temp)
    if [[ -z "$raw" ]]; then
      problem "temp read failed during wait"
      sleep 10
    else
      delta=$(awk -v a="$raw" -v b="$target" 'BEGIN{d=a-b; if(d<0)d=-d; printf "%.2f", d}')
      beat "temp=$raw target=$target delta=$delta"
      awk -v d="$delta" 'BEGIN{exit !(d<=3)}' && return 0
    fi
    if (( now >= end )); then
      problem "temperature did not reach within 3C of $target (last=$raw) after 40 min"
      return 1
    fi
    sleep 15
  done
}

settle_idle() {
  # Wait until temperature is steady (<=1C over 60s) so the run does not start on another job's tail.
  local end prev cur delta now
  end=$(date +%s)
  end=$((end + 1800))
  PHASE=settle
  prev=$(read_temp)
  log "settle start temp=$prev"
  while true; do
    sleep 60
    cur=$(read_temp)
    now=$(date +%s)
    delta=$(awk -v a="${cur:-0}" -v b="${prev:-0}" 'BEGIN{d=a-b; if(d<0)d=-d; printf "%.2f", d}')
    beat "settle temp=$cur prev=$prev delta=$delta"
    if [[ -n "$cur" && -n "$prev" ]] && awk -v d="$delta" 'BEGIN{exit !(d<=1)}'; then
      log "settle done temp=$cur"
      return 0
    fi
    prev=$cur
    if (( now >= end )); then
      problem "temperature did not settle within 30 min (last=$cur)"
      return 1
    fi
  done
}

to_stock() {
  PHASE=swap-stock
  beat "unbinding nvidia_rs"
  log "swap to stock nvidia.ko 580.178.04"
  stop_load
  stop_samplers
  sudo /usr/local/sbin/nvdriver-bind-dev-nodes --unbind >> "$LOGDIR/run.log" 2>&1
  echo "$BDF" | sudo tee /sys/bus/pci/drivers/nvidia_rs/unbind >> "$LOGDIR/run.log"
  sudo rmmod nvidia_rs >> "$LOGDIR/run.log" 2>&1
  if lsmod | awk '$1=="nvidia_rs"{found=1} END{exit !found}'; then
    problem "nvidia_rs still loaded after rmmod"
    lsmod | grep nvidia >> "$LOGDIR/run.log" || true
    sudo fuser -v /dev/nvidia0 /dev/nvidiactl /dev/nvidia-uvm /dev/nvidia-rs-rmapi-gpu0 >> "$LOGDIR/run.log" 2>&1 || true
    return 1
  fi
  sudo insmod "$HOME/nvidia-dl/ex/kernel/nvidia.ko" >> "$LOGDIR/run.log" 2>&1
  sudo insmod "$HOME/nvidia-dl/ex/kernel/nvidia-uvm.ko" >> "$LOGDIR/run.log" 2>&1
  sudo nvidia-modprobe -c0 -u >> "$LOGDIR/run.log" 2>&1
  local i
  for i in $(seq 1 30); do
    if nvidia-smi --query-gpu=name,driver_version,temperature.gpu,fan.speed --format=csv,noheader >> "$LOGDIR/stock-identity.csv" 2>>"$LOGDIR/run.log"; then
      log "stock nvidia-smi is up"
      return 0
    fi
    sleep 2
  done
  problem "nvidia-smi failed after stock insmod"
  return 1
}

# --- main ---
: > "$LOGDIR/run.log"
: > "$LOGDIR/problems.txt"
beat "preflight"
log "host=$(hostname) kernel=$(uname -r)"

owner=$(/usr/local/bin/gpu-owner-ctl status 2>/dev/null || true)
log "gpu_owner=$owner"
case "$owner" in
  grok*|*" grok "*) ;;
  *)
    problem "GPU owner is not grok: $owner"
    exit 1
    ;;
esac

if [[ ! -d /sys/module/nvidia_rs || -d /sys/module/nvidia ]]; then
  problem "preflight expected only nvidia_rs loaded"
  lsmod | grep nvidia >> "$LOGDIR/run.log" || true
  exit 1
fi
ver=$(cat /sys/module/nvidia_rs/srcversion)
fanp=$(cat /sys/module/nvidia_rs/parameters/gp10x_fan_pmu)
log "preflight srcversion=$ver gp10x_fan_pmu=$fanp"
if [[ "$ver" != "$EXPECTED_SRCVERSION" || "$fanp" != "1" ]]; then
  problem "preflight version/fan option mismatch ver=$ver fan=$fanp"
  exit 1
fi

if ss -ltn | grep -q ':8099 '; then
  problem "port 8099 is already in use; stopping leftover llama"
  stop_load
  if ss -ltn | grep -q ':8099 '; then
    problem "port 8099 still in use"
    exit 1
  fi
fi

cat > "$LOGDIR/gen-payload.json" <<'JSON'
{"model":"qwen","messages":[{"role":"user","content":"Write a continuous technical narrative about forced-air heat exchangers, fan laws, boundary layers, and data-center cooling. Do not summarize or conclude. Keep adding sections, worked numerical examples, and failure cases until you hit the token limit."}],"max_tokens":2000,"temperature":0.7,"stream":false}
JSON

smi_ours_once --query-gpu=name,driver_version,vbios_version,temperature.gpu,fan.speed,clocks.sm,power.draw --format=csv > "$LOGDIR/ours-identity.csv" 2>>"$LOGDIR/run.log" || problem "ours identity query failed"
log "ours identity: $(tr '\n' ' ' < "$LOGDIR/ours-identity.csv")"

if ! settle_idle; then
  exit 1
fi

if ! run_profile ours; then
  problem "ours profile failed"
  exit 1
fi

# Idle reference: mean temperature over the ours idle window.
OURS_IDLE_MEAN=$(python3 - "$LOGDIR" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
# analyze.py lives in LOGDIR
import importlib.util
p = Path(sys.argv[1]) / "analyze.py"
spec = importlib.util.spec_from_file_location("fan_analyze", p)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
s = mod.summarize("ours", p.parent / "ours-smi.csv", p.parent / "ours-markers.txt")
val = s.get("idle_start_c")
if val is None:
    raise SystemExit(2)
print(f"{val:.2f}")
PY
) || { problem "could not read ours idle start temp"; exit 1; }
log "ours idle start temp C=$OURS_IDLE_MEAN"

if ! to_stock; then
  problem "swap to stock failed"
  exit 1
fi

if ! wait_temp_near "$OURS_IDLE_MEAN"; then
  problem "refusing stock run: start temperature not within 3C"
  exit 1
fi

if ! run_profile stock; then
  problem "stock profile failed"
  exit 1
fi

PHASE=analyze
beat "analyzing"
if ! python3 "$LOGDIR/analyze.py" "$LOGDIR" > "$LOGDIR/summary.stdout" 2>>"$LOGDIR/run.log"; then
  problem "analyzer failed"
  exit 1
fi

PHASE=restore
if ! ensure_ours; then
  problem "final restore failed"
  exit 1
fi
SUCCESS=1
log "measurement complete"
exit 0
