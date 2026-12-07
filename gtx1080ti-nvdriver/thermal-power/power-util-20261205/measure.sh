#!/bin/bash
# Board power and nvidia-smi utilisation: nvidia_rs vs stock on the bench 1080 Ti.
# Measurement only. Always returns the machine to production nvidia_rs.
set -u
export LC_ALL=C

LOGDIR="$HOME/nvdriver-logs/power-util-20261205"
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
GEN_PID=""
WE_OWN=0
OURS_IDLE_START=""

log() { echo "$(date -Is) PHASE=$PHASE $*" | tee -a "$LOGDIR/run.log"; }
beat() {
  echo "$(date -Is) $PHASE $*" > "$LOGDIR/heartbeat"
  echo "PHASE=$PHASE $(date -Is) $*" > "$LOGDIR/state"
}
problem() { echo "$(date -Is) $*" | tee -a "$LOGDIR/problems.txt" >> "$LOGDIR/run.log"; }

stop_samplers() {
  if [[ -f "$LOGDIR/sampler.pids" ]]; then
    local pid
    while read -r pid; do
      [[ -z "${pid:-}" ]] && continue
      kill -TERM -- "-$pid" 2>/dev/null || kill -TERM "$pid" 2>/dev/null || true
    done < "$LOGDIR/sampler.pids"
    sleep 1
    while read -r pid; do
      [[ -z "${pid:-}" ]] && continue
      kill -KILL -- "-$pid" 2>/dev/null || kill -KILL "$pid" 2>/dev/null || true
    done < "$LOGDIR/sampler.pids"
    : > "$LOGDIR/sampler.pids"
  fi
  if [[ -f "$LOGDIR/rapl.pid" ]]; then
    local rpid
    rpid=$(cat "$LOGDIR/rapl.pid" 2>/dev/null || true)
    if [[ -n "${rpid:-}" ]]; then
      sudo kill -TERM "$rpid" 2>/dev/null || true
    fi
    rm -f "$LOGDIR/rapl.pid"
  fi
  sudo pkill -f "query-gpu=power.draw,clocks.sm,clocks.mem,temperature.gpu" 2>/dev/null || true
  sudo pkill -f "intel-rapl:0/energy_uj" 2>/dev/null || true
}

stop_load() {
  if [[ -n "${GEN_PID:-}" ]]; then
    kill -TERM "$GEN_PID" 2>/dev/null || true
    wait "$GEN_PID" 2>/dev/null || true
    GEN_PID=""
  fi
  if [[ -n "${SERVER_PID:-}" ]]; then
    sudo kill -INT "$SERVER_PID" 2>/dev/null || kill -INT "$SERVER_PID" 2>/dev/null || true
  fi
  if [[ -x "$HOME/stop.sh" ]]; then
    "$HOME/stop.sh" >> "$LOGDIR/run.log" 2>&1 || true
  fi
  if [[ -n "${SERVER_PID:-}" ]]; then
    local i
    for i in 1 2 3 4 5 6 7 8 9 10; do
      kill -0 "$SERVER_PID" 2>/dev/null || break
      sleep 1
    done
    sudo kill -KILL "$SERVER_PID" 2>/dev/null || true
    SERVER_PID=""
  fi
  sudo pkill -KILL -f "bin/llama-server" 2>/dev/null || true
  pkill -f "127.0.0.1:8099" 2>/dev/null || true
}

smi_ours_once() {
  sudo python3 "$LAUNCHER" \
    --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 \
    --bdf 0="$BDF" -- \
    nvidia-smi "$@"
}

read_temp() {
  local raw d n
  if [[ -d /sys/module/nvidia && ! -d /sys/module/nvidia_rs ]]; then
    raw=$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits 2>>"$LOGDIR/run.log" || true)
    raw=${raw//[^0-9.]/}
    echo "$raw"
    return
  fi
  for d in /sys/class/hwmon/hwmon*; do
    n=$(cat "$d/name" 2>/dev/null || true)
    if [[ "$n" == nvdriver || "$n" == nvidia ]]; then
      raw=$(cat "$d/temp1_input" 2>/dev/null || true)
      if [[ -n "$raw" ]]; then
        awk -v m="$raw" 'BEGIN{printf "%.1f", m/1000}'
        return
      fi
    fi
  done
  raw=$(smi_ours_once --query-gpu=temperature.gpu --format=csv,noheader,nounits 2>>"$LOGDIR/run.log" || true)
  raw=${raw//[^0-9.]/}
  echo "$raw"
}

ensure_ours() {
  local ver attempt
  if [[ -d /sys/module/nvidia_rs && ! -d /sys/module/nvidia ]]; then
    ver=$(cat /sys/module/nvidia_rs/srcversion 2>/dev/null || echo missing)
    log "nvidia_rs already loaded srcversion=$ver"
    sudo /usr/local/sbin/nvdriver-bind-dev-nodes >> "$LOGDIR/run.log" 2>&1 || problem "bind-dev-nodes failed while nvidia_rs was loaded"
    if [[ "$ver" != "$EXPECTED_SRCVERSION" ]]; then
      problem "srcversion is $ver, expected $EXPECTED_SRCVERSION"
      return 1
    fi
    return 0
  fi
  PHASE=restore
  beat "restoring nvidia_rs"
  log "RESTORING production nvidia_rs"
  stop_load
  stop_samplers
  for attempt in 1 2 3; do
    if [[ -d /sys/module/nvidia || -d /sys/module/nvidia_uvm ]]; then
      sudo rmmod nvidia_uvm nvidia >> "$LOGDIR/run.log" 2>&1 || {
        sudo rmmod nvidia_uvm >> "$LOGDIR/run.log" 2>&1 || true
        sudo rmmod nvidia >> "$LOGDIR/run.log" 2>&1 || true
      }
    fi
    if [[ ! -d /sys/module/nvidia && ! -d /sys/module/nvidia_uvm ]]; then
      break
    fi
    problem "stock module still loaded after rmmod attempt $attempt"
    sudo fuser -v /dev/nvidia0 /dev/nvidiactl /dev/nvidia-uvm >> "$LOGDIR/run.log" 2>&1 || true
    sudo pkill -KILL -f "bin/llama-server" 2>/dev/null || true
    sleep 3
  done
  if [[ -d /sys/module/nvidia ]]; then
    problem "stock nvidia.ko still loaded; not freeing the GPU"
    lsmod | grep nvidia >> "$LOGDIR/run.log" || true
    sudo dmesg -T | tail -40 >> "$LOGDIR/run.log" || true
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
  log "restored srcversion=$ver fan_pmu=$(cat /sys/module/nvidia_rs/parameters/gp10x_fan_pmu 2>/dev/null || echo missing) boost3=$(cat /sys/module/nvidia_rs/parameters/gp10x_boost3 2>/dev/null || echo missing)"
  if [[ "$ver" != "$EXPECTED_SRCVERSION" ]]; then
    problem "restored srcversion $ver != $EXPECTED_SRCVERSION"
    return 1
  fi
  if [[ -d /sys/module/nvidia ]]; then
    problem "stock nvidia still loaded alongside nvidia_rs"
    return 1
  fi
  if ! sudo timeout 60 python3 "$LAUNCHER" \
      --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0="$BDF" -- \
      nvidia-smi --query-gpu=name,driver_version,temperature.gpu,power.draw,clocks.sm --format=csv,noheader \
      > "$LOGDIR/restore-smi.txt" 2>>"$LOGDIR/run.log"; then
    problem "nvidia-smi through the launcher failed after restore"
    return 1
  fi
  log "restore smi: $(tr '\n' ' ' < "$LOGDIR/restore-smi.txt")"
  return 0
}

cleanup() {
  local rc=$? er owner
  trap - EXIT INT TERM
  set +e
  log "CLEANUP rc=$rc success=$SUCCESS we_own=$WE_OWN"
  er=0
  if [[ "$WE_OWN" -eq 1 ]]; then
    stop_load
    stop_samplers
    ensure_ours
    er=$?
    if [[ "$er" -eq 0 ]]; then
      owner=$(/usr/local/bin/gpu-owner-ctl status 2>/dev/null || true)
      case "$owner" in
        "grok power+util vs stock"*)
          "$HOME/bin/bench-gpu" free >> "$LOGDIR/run.log" 2>&1 || problem "bench-gpu free failed"
          ;;
      esac
      log "gpu_owner_after=$(/usr/local/bin/gpu-owner-ctl status 2>/dev/null || true)"
    else
      problem "keeping GPU lock because production nvidia_rs is not restored"
    fi
  fi
  if [[ "$SUCCESS" -eq 1 && "$er" -eq 0 ]]; then
    echo "DONE $(date -Is) srcversion=$(cat /sys/module/nvidia_rs/srcversion 2>/dev/null) owner=$(/usr/local/bin/gpu-owner-ctl status 2>/dev/null)" | tee "$LOGDIR/state" >> "$LOGDIR/run.log"
  else
    echo "FAILED rc=$rc ensure=$er phase=$PHASE $(date -Is) srcversion=$(cat /sys/module/nvidia_rs/srcversion 2>/dev/null || echo none) nvidia_loaded=$([[ -d /sys/module/nvidia ]] && echo yes || echo no)" | tee "$LOGDIR/state" >> "$LOGDIR/run.log"
  fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

try_take() {
  local owner
  owner=$(/usr/local/bin/gpu-owner-ctl status 2>/dev/null || true)
  log "owner=$owner"
  case "$owner" in
    "grok power+util vs stock"*)
      WE_OWN=1
      return 0
      ;;
  esac
  if "$HOME/bin/bench-gpu" take grok "power+util vs stock" >> "$LOGDIR/run.log" 2>&1; then
    WE_OWN=1
    log "took GPU: $(/usr/local/bin/gpu-owner-ctl status)"
    return 0
  fi
  return 1
}

wait_for_gpu() {
  local start limit now remain
  PHASE=wait-gpu
  start=$(date +%s)
  limit=$((start + 5400))
  while true; do
    now=$(date +%s)
    if (( now >= limit )); then
      problem "GPU still held after 90 min"
      return 1
    fi
    if try_take; then
      return 0
    fi
    remain=$((limit - $(date +%s)))
    beat "GPU held, retry in 180s remain=${remain}s"
    if (( remain <= 0 )); then
      problem "GPU still held after 90 min"
      return 1
    fi
    if (( remain > 180 )); then
      sleep 180
    else
      sleep "$remain"
    fi
  done
}

settle_before_ours() {
  local start prev cur delta now
  PHASE=ours-settle
  start=$(date +%s)
  prev=$(read_temp)
  log "settle start temp=$prev"
  beat "settle temp=$prev"
  while true; do
    sleep 60
    cur=$(read_temp)
    now=$(date +%s)
    delta=$(awk -v a="${cur:-0}" -v b="${prev:-0}" 'BEGIN{d=a-b; if(d<0)d=-d; printf "%.2f", d}')
    beat "settle temp=$cur prev=$prev delta=$delta elapsed=$((now - start))s"
    if [[ -n "$cur" && -n "$prev" ]] && awk -v d="$delta" -v c="$cur" -v e="$((now - start))" 'BEGIN{exit !((d<=1) && (c<=50 || e>=900))}'; then
      log "settle done temp=$cur"
      return 0
    fi
    prev=$cur
    if (( now - start >= 1500 )); then
      problem "temperature did not settle within 25 min (last=$cur); measuring anyway"
      return 0
    fi
  done
}

wait_temp_near() {
  local target=$1 start now cur delta
  PHASE=stock-settle
  start=$(date +%s)
  log "wait for stock temp within 3C of $target"
  while true; do
    sleep 20
    cur=$(read_temp)
    now=$(date +%s)
    delta=$(awk -v a="${cur:-99}" -v b="$target" 'BEGIN{d=a-b; if(d<0)d=-d; printf "%.2f", d}')
    beat "stock settle temp=$cur target=$target delta=$delta"
    if [[ -n "$cur" ]] && awk -v d="$delta" 'BEGIN{exit !(d<=3)}'; then
      log "stock temp $cur is within 3C of $target"
      return 0
    fi
    if (( now - start >= 1800 )); then
      problem "stock temp $cur not within 3C of $target after 30 min; measuring anyway"
      return 0
    fi
  done
}

start_samplers() {
  local mode=$1 tag=$2
  : > "$LOGDIR/sampler.pids"
  rm -f "$LOGDIR/rapl.pid"
  setsid "$LOGDIR/sample-smi.sh" "$mode" "$LOGDIR/${tag}-smi.csv" "$LOGDIR/${tag}-smi.err" < /dev/null &
  echo $! >> "$LOGDIR/sampler.pids"
  setsid "$LOGDIR/sample-rapl.sh" "$LOGDIR/${tag}-rapl.csv" "$LOGDIR/rapl.pid" < /dev/null &
  echo $! >> "$LOGDIR/sampler.pids"
  local i
  for i in $(seq 1 45); do
    if [[ -s "$LOGDIR/${tag}-smi.csv" && -s "$LOGDIR/${tag}-rapl.csv" ]]; then
      return 0
    fi
    sleep 2
  done
  problem "sampler produced no samples for $tag"
  tail -40 "$LOGDIR/${tag}-smi.err" >> "$LOGDIR/run.log" || true
  return 1
}

sample_for() {
  local seconds=$1 label=$2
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
    if [[ -n "${SERVER_PID:-}" ]] && ! kill -0 "$SERVER_PID" 2>/dev/null; then
      problem "llama-server exited during load"
      tail -40 "$LOGDIR/${1}-server.log" >> "$LOGDIR/run.log" || true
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
  local tag=$1 seconds=$2
  local end now rem code n=0 fails=0 url payload work=0
  end=$(date +%s)
  end=$((end + seconds))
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
    local body codefile cpid curlrc
    body=$(mktemp)
    codefile=$(mktemp)
    curl -sS -m "$rem" -o "$body" -w "%{http_code}" \
      "$url" -H 'Content-Type: application/json' --data-binary @"$payload" > "$codefile" &
    cpid=$!
    echo 1 > "$LOGDIR/${tag}-gen.started"
    curlrc=0
    wait "$cpid" || curlrc=$?
    code=$(cat "$codefile" 2>/dev/null || echo curl_fail)
    local bytes
    bytes=$(wc -c < "$body" | tr -d ' ')
    echo "$(date -Is) request=$n http=$code curl=$curlrc url=$url bytes=$bytes" >> "$LOGDIR/${tag}-gen.log"
    echo "$work" > "$LOGDIR/${tag}-gen.work"
    if [[ "$code" == "200" ]]; then
      work=$((work + 1))
      fails=0
      echo "$work" > "$LOGDIR/${tag}-gen.work"
    elif [[ "$curlrc" -eq 28 && "$bytes" -gt 100 ]]; then
      work=$((work + 1))
      fails=0
      echo "$work" > "$LOGDIR/${tag}-gen.work"
    else
      fails=$((fails + 1))
      problem "generation http=$code curl=$curlrc on request $n ($(head -c 240 "$body" 2>/dev/null | tr '\n' ' '))"
      if [[ "$n" -eq 1 && "$url" == *chat/completions* ]]; then
        url="http://127.0.0.1:8099/v1/completions"
        cat > "$LOGDIR/gen-payload.json" <<'JSON'
{"model":"qwen","prompt":"Write a continuous technical narrative about GDDR5X memory controllers, clock gating, and board power. Do not summarize. Keep adding sections and numerical examples until the token limit.","max_tokens":4096,"temperature":0.7,"stream":false}
JSON
        log "switched generation endpoint to $url"
      elif [[ "$n" -le 2 && "$url" == *v1/completions* ]]; then
        url="http://127.0.0.1:8099/completion"
        cat > "$LOGDIR/gen-payload.json" <<'JSON'
{"prompt":"Write a continuous technical narrative about GDDR5X memory controllers, clock gating, and board power. Do not summarize. Keep adding sections and numerical examples until the token limit.","n_predict":4096,"temperature":0.7,"stream":false}
JSON
        log "switched generation endpoint to $url"
      fi
      if (( fails >= 5 )); then
        rm -f "$body" "$codefile"
        problem "aborting generation after $fails failed requests"
        echo "$work" > "$LOGDIR/${tag}-gen.work"
        return 1
      fi
    fi
    rm -f "$body" "$codefile"
  done
  echo "$work" > "$LOGDIR/${tag}-gen.work"
  log "generation window done requests_started=$n work=$work"
  return 0
}

run_trace() {
  local mode=$1
  local so="$LOGDIR/rmstat_params.so"
  local logf="$LOGDIR/${mode}-rm.log"
  local out="$LOGDIR/${mode}-rm-smi.out"
  local err="$LOGDIR/${mode}-rm-smi.err"
  : > "$logf"
  log "RM trace $mode"
  if [[ "$mode" == ours ]]; then
    sudo timeout 90 python3 "$LAUNCHER" \
      --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 \
      --bdf 0="$BDF" -- \
      env LD_PRELOAD="$so" RMSTAT_LOG="$logf" \
      nvidia-smi --query-gpu=utilization.gpu,utilization.memory --format=csv \
      > "$out" 2> "$err"
  else
    timeout 45 env LD_PRELOAD="$so" RMSTAT_LOG="$logf" \
      nvidia-smi --query-gpu=utilization.gpu,utilization.memory --format=csv \
      > "$out" 2> "$err"
  fi
  local rc=$?
  log "RM trace $mode rc=$rc bytes=$(wc -c < "$logf" 2>/dev/null || echo 0) csv=$(tr '\n' ' ' < "$out" 2>/dev/null)"
  if ! grep -q "cmd=2080a097" "$logf" 2>/dev/null; then
    problem "trace $mode did not capture 0x2080a097 (rc=$rc)"
  fi
  return 0
}

run_idle() {
  local mode=$1
  PHASE="${mode}-idle"
  beat "idle start"
  log "idle 180s mode=$mode temp=$(read_temp)"
  if pgrep -f "bin/llama-server" >/dev/null; then
    problem "llama-server still running at idle start"
    stop_load
  fi
  if ! start_samplers "$mode" "${mode}-idle"; then
    stop_samplers
    return 1
  fi
  if [[ "$mode" == ours ]]; then
    OURS_IDLE_START=$(awk -F, 'NR==1{print $5; exit}' "$LOGDIR/ours-idle-smi.csv" 2>/dev/null || true)
    OURS_IDLE_START=${OURS_IDLE_START// /}
    log "ours idle first temp=$OURS_IDLE_START"
  fi
  sample_for 180 "idle"
  stop_samplers
  log "idle done lines=$(wc -l < "$LOGDIR/${mode}-idle-smi.csv" 2>/dev/null || echo 0)"
  return 0
}

run_load() {
  local mode=$1
  PHASE="${mode}-load"
  beat "starting llama-server"
  log "load mode=$mode"
  if [[ "$mode" == ours ]]; then
    "$HOME/crun.sh" build server \
      -m "$MODEL" -ngl 99 -fa on --host 127.0.0.1 --port 8099 --parallel 1 --no-webui \
      -ctk q8_0 -ctv q8_0 -t 7 -c 32768 --n-cpu-moe 24 \
      > "$LOGDIR/${mode}-server.log" 2>&1 &
  else
    env LD_LIBRARY_PATH="$LIBPATH" "$LLAMA_BIN" \
      -m "$MODEL" -ngl 99 -fa on --host 127.0.0.1 --port 8099 --parallel 1 --no-webui \
      -ctk q8_0 -ctv q8_0 -t 7 -c 32768 --n-cpu-moe 24 \
      > "$LOGDIR/${mode}-server.log" 2>&1 &
  fi
  SERVER_PID=$!
  echo "$SERVER_PID" > "$LOGDIR/${mode}-server.pid"
  log "server pid=$SERVER_PID"
  if ! wait_server "$mode"; then
    stop_load
    return 1
  fi
  PHASE="${mode}-gen"
  beat "generation"
  gen_loop "$mode" 600 &
  GEN_PID=$!
  sleep 3
  if ! start_samplers "$mode" "${mode}-load"; then
    stop_load
    stop_samplers
    return 1
  fi
  local t_start now elapsed traced=0
  t_start=$(date +%s)
  while true; do
    now=$(date +%s)
    elapsed=$((now - t_start))
    if (( elapsed >= 180 )); then
      break
    fi
    if (( elapsed >= 40 && traced == 0 )); then
      PHASE="${mode}-trace"
      beat "rm trace"
      run_trace "$mode" || true
      traced=1
      PHASE="${mode}-gen"
      continue
    fi
    beat "load elapsed=${elapsed}s"
    sleep 10
  done
  stop_load
  stop_samplers
  local work
  work=$(cat "$LOGDIR/${mode}-gen.work" 2>/dev/null || echo 0)
  log "load done lines=$(wc -l < "$LOGDIR/${mode}-load-smi.csv" 2>/dev/null || echo 0) work=$work"
  if [[ "${work:-0}" -lt 1 && ! -f "$LOGDIR/${mode}-gen.started" ]]; then
    problem "no generation started during $mode load"
    return 1
  fi
  if [[ "${work:-0}" -lt 1 ]]; then
    log "generation request was still in flight at the end of the $mode window"
  fi
  return 0
}

to_stock() {
  PHASE=swap-stock
  beat "unbinding nvidia_rs"
  log "swap to stock nvidia.ko"
  stop_load
  stop_samplers
  sudo /usr/local/sbin/nvdriver-bind-dev-nodes --unbind >> "$LOGDIR/run.log" 2>&1
  echo "$BDF" | sudo tee /sys/bus/pci/drivers/nvidia_rs/unbind >> "$LOGDIR/run.log"
  if ! sudo timeout 40 rmmod nvidia_rs >> "$LOGDIR/run.log" 2>&1; then
    problem "rmmod nvidia_rs failed"
    lsmod | grep nvidia >> "$LOGDIR/run.log" || true
    sudo fuser -v /dev/nvidia0 /dev/nvidiactl /dev/nvidia-uvm /dev/nvidia-rs-rmapi-gpu0 >> "$LOGDIR/run.log" 2>&1 || true
    return 1
  fi
  if lsmod | awk '$1=="nvidia_rs"{found=1} END{exit !found}'; then
    problem "nvidia_rs still loaded after rmmod"
    return 1
  fi
  sudo insmod "$HOME/nvidia-dl/ex/kernel/nvidia.ko" >> "$LOGDIR/run.log" 2>&1
  sudo insmod "$HOME/nvidia-dl/ex/kernel/nvidia-uvm.ko" >> "$LOGDIR/run.log" 2>&1
  sudo nvidia-modprobe -c0 -u >> "$LOGDIR/run.log" 2>&1
  local i
  for i in $(seq 1 30); do
    if nvidia-smi --query-gpu=name,driver_version,temperature.gpu,power.draw,clocks.sm,pstate --format=csv,noheader >> "$LOGDIR/stock-identity.csv" 2>>"$LOGDIR/run.log"; then
      log "stock nvidia-smi is up: $(tail -1 "$LOGDIR/stock-identity.csv")"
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
echo $$ > "$LOGDIR/measure.pid"
beat "preflight"
log "host=$(hostname) kernel=$(uname -r)"

if ! wait_for_gpu; then
  exit 1
fi

if [[ ! -d /sys/module/nvidia_rs || -d /sys/module/nvidia ]]; then
  problem "preflight expected only nvidia_rs loaded"
  lsmod | grep nvidia >> "$LOGDIR/run.log" || true
  exit 1
fi
ver=$(cat /sys/module/nvidia_rs/srcversion)
log "preflight srcversion=$ver fan_pmu=$(cat /sys/module/nvidia_rs/parameters/gp10x_fan_pmu 2>/dev/null || echo missing) boost3=$(cat /sys/module/nvidia_rs/parameters/gp10x_boost3 2>/dev/null || echo missing) mclk_p0=$(cat /sys/module/nvidia_rs/parameters/gp10x_mclk_p0 2>/dev/null || echo missing) idle_pstate=$(cat /sys/module/nvidia_rs/parameters/idle_pstate 2>/dev/null || echo missing)"
if [[ "$ver" != "$EXPECTED_SRCVERSION" ]]; then
  problem "preflight srcversion $ver != $EXPECTED_SRCVERSION"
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

gcc -shared -fPIC -O2 -Wall -o "$LOGDIR/rmstat_params.so" "$LOGDIR/rmstat_params.c" -ldl >> "$LOGDIR/run.log" 2>&1 || {
  problem "gcc rmstat_params failed"
  exit 1
}

cat > "$LOGDIR/gen-payload.json" <<'JSON'
{"model":"qwen","messages":[{"role":"user","content":"Write a continuous technical narrative about GDDR5X memory controllers, clock gating, and board power. Do not summarize or conclude. Keep adding sections, worked numerical examples, and failure cases until you hit the token limit."}],"max_tokens":4096,"temperature":0.7,"stream":false}
JSON

smi_ours_once --query-gpu=name,driver_version,vbios_version,temperature.gpu,clocks.sm,clocks.mem,power.draw,power.limit,pstate,utilization.gpu,utilization.memory --format=csv > "$LOGDIR/ours-identity.csv" 2>>"$LOGDIR/run.log" || problem "ours identity query failed"
log "ours identity: $(tr '\n' ' ' < "$LOGDIR/ours-identity.csv")"

if ! settle_before_ours; then
  exit 1
fi

if ! run_idle ours; then
  problem "ours idle failed"
  exit 1
fi

if ! run_load ours; then
  problem "ours load failed; continuing to stock so the comparison is not dropped"
fi

if [[ -z "${OURS_IDLE_START:-}" ]]; then
  OURS_IDLE_START=$(read_temp)
  problem "ours idle start temp missing; using current $OURS_IDLE_START"
fi

if ! to_stock; then
  problem "swap to stock failed"
  exit 1
fi

if ! wait_temp_near "$OURS_IDLE_START"; then
  problem "stock temperature wait failed"
fi

if ! run_idle stock; then
  problem "stock idle failed"
  exit 1
fi

if ! run_load stock; then
  problem "stock load failed"
  if ! grep -q "cmd=2080a097" "$LOGDIR/stock-rm.log" 2>/dev/null; then
    run_trace stock || true
  fi
fi

PHASE=analyze
beat "analyzing"
if ! python3 "$LOGDIR/analyze.py" "$LOGDIR" > "$LOGDIR/summary.txt" 2>>"$LOGDIR/run.log"; then
  problem "analyzer failed"
else
  log "summary written"
fi

PHASE=restore
if ! ensure_ours; then
  problem "final restore failed"
  exit 1
fi
SUCCESS=1
log "measurement complete"
exit 0
