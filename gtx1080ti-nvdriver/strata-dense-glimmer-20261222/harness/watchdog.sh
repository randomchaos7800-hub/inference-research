#!/bin/bash
# 90 min ceiling for the whole Glimmer window.
# SIGSTOP only the isolated sm_61 strata-glimmer if either card stays over 85 C.
# Frees the GPU owner only when it starts with grok. Never signals the production binary.
set -u
BASE=$HOME/engines/strata-0238
STAMP=$BASE/harness/TAKE_STAMP
DONE=$BASE/harness/WINDOW_DONE
STOP=$BASE/harness/STOP
LOG=$BASE/harness/watchdog.log
STATUS=$BASE/harness/STATUS
export XDG_RUNTIME_DIR=/run/user/1000
export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus
export TZ=America/Los_Angeles

mile() { echo "$(date -Is) $*" | tee -a "$LOG"; }

isolated_pids() {
  local d exe
  for d in /proc/[0-9]*; do
    exe=$(readlink "$d/exe" 2>/dev/null || true)
    case "$exe" in
      /home/dino/engines/strata-0238/build-sm61/strata-glimmer) echo "${d#/proc/}" ;;
    esac
  done
}

kill_isolated() {
  local sig=$1 p
  for p in $(isolated_pids); do
    sudo -n kill "-$sig" "$p" 2>/dev/null || true
  done
}

echo "ARMED $(date -Is)" >> "$LOG"
for _ in $(seq 1 60); do
  [[ -f "$STAMP" ]] && break
  sleep 5
done
if [[ ! -f "$STAMP" ]]; then
  mile "NO_STAMP exit without free"
  exit 0
fi
t0=$(cat "$STAMP")
deadline=$((t0 + 90 * 60))
mile "STAMP $t0 DEADLINE $deadline now $(date +%s)"
hot_since=0
while [[ ! -f "$DONE" ]]; do
  now=$(date +%s)
  tA=$(cat /sys/class/hwmon/hwmon2/temp1_input 2>/dev/null || echo 0)
  tB=$(cat /sys/class/hwmon/hwmon3/temp1_input 2>/dev/null || echo 0)
  if [[ "$tA" -gt 85000 || "$tB" -gt 85000 ]]; then
    echo "HOT g0=$tA g1=$tB $(date -Is)" >> "$LOG"
    kill_isolated STOP
    if [[ "$hot_since" -eq 0 ]]; then hot_since=$now; fi
    if [[ $((now - hot_since)) -gt 180 ]]; then
      mile "HOT_TOO_LONG g0=$tA g1=$tB"
      echo "FAILED hot" > "$STATUS"
      touch "$STOP"
      deadline=$now
    fi
  elif [[ "$hot_since" -ne 0 ]]; then
    echo "COOL g0=$tA g1=$tB resume $(date -Is)" >> "$LOG"
    kill_isolated CONT
    hot_since=0
  fi
  if [[ "$now" -ge "$deadline" ]]; then
    mile "DEADLINE force stop"
    echo "FAILED deadline" > "$STATUS"
    touch "$STOP"
    if [[ -f "$BASE/harness/run.pid" ]]; then
      kill -TERM "$(cat "$BASE/harness/run.pid")" 2>/dev/null || true
    fi
    kill_isolated TERM
    sleep 2
    kill_isolated KILL
    # The run script's EXIT trap is the primary restore. Step in if owner stays grok.
    for _ in $(seq 1 24); do
      owner=$(/usr/local/bin/gpu-owner-ctl status 2>/dev/null || true)
      case "$owner" in
        grok*) sleep 5 ;;
        *) break ;;
      esac
    done
    owner=$(/usr/local/bin/gpu-owner-ctl status 2>/dev/null || true)
    echo "OWNER_AFTER_WAIT $owner" >> "$LOG"
    unit=$(systemctl is-active llama-qwen4.service 2>/dev/null || true)
    if [[ "$owner" == grok* ]]; then
      "$HOME/bin/bench-gpu" free --resume >> "$LOG" 2>&1 || true
    elif [[ "$unit" != active ]]; then
      "$HOME/bin/bench-serve" on >> "$LOG" 2>&1 || true
    fi
    systemctl --user start qwen4-play >> "$LOG" 2>&1 || true
    h=$(curl -s -m 3 http://10.0.0.20:8040/health || true)
    p=$(curl -s -m 3 http://10.0.0.20:8041/health || true)
    mile "HEALTH_FINAL $h"
    mile "PLAY_FINAL $p"
    date +%s > "$DONE"
    echo "$h" | grep -q '"loaded": true' && exit 0 || exit 1
  fi
  sleep 5
done
mile "WINDOW_DONE clean"
exit 0
