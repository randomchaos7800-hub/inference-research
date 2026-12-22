#!/bin/bash
# Armed before bench-gpu take. Forces free 75 minutes after TAKE_STAMP.
# SIGSTOP only the isolated 0.2.37 engine if either card passes 85 C.
# Frees only when GPU_OWNER starts with grok. Never signals the production binary.
set -u
BASE=$HOME/engines/strata-0237
STAMP=$BASE/TAKE_STAMP
DONE=$BASE/WINDOW_DONE
STOP=$BASE/STOP
LOG=$BASE/watchdog.log
MILE=$BASE/milestones.log
export XDG_RUNTIME_DIR=/run/user/1000
export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus
export TZ=America/Los_Angeles

mile() { echo "$(date -Is) $*" | tee -a "$LOG" >> "$MILE"; }

isolated_pids() {
  local d exe
  for d in /proc/[0-9]*; do
    exe=$(readlink "$d/exe" 2>/dev/null || true)
    case "$exe" in
      /home/dino/engines/strata-0237/engine/strata*) echo "${d#/proc/}" ;;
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
for _ in $(seq 1 240); do
  [[ -f "$STAMP" ]] && break
  sleep 5
done
if [[ ! -f "$STAMP" ]]; then
  mile "NO_STAMP exit without free"
  exit 0
fi
t0=$(cat "$STAMP")
deadline=$((t0 + 75 * 60))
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
      mile "HOT_TOO_LONG forcing free g0=$tA g1=$tB"
      deadline=$now
    fi
  elif [[ "$hot_since" -ne 0 ]]; then
    echo "COOL g0=$tA g1=$tB resume $(date -Is)" >> "$LOG"
    kill_isolated CONT
    hot_since=0
  fi
  if [[ "$now" -ge "$deadline" ]]; then
    mile "DEADLINE force free"
    touch "$STOP"
    if [[ -f "$BASE/run.pid" ]]; then
      kill -TERM "$(cat "$BASE/run.pid")" 2>/dev/null || true
    fi
    kill_isolated TERM
    # The run script's EXIT trap is the primary restore. Step in if it does not.
    for _ in $(seq 1 24); do
      owner=$(/usr/local/bin/gpu-owner-ctl status 2>/dev/null || true)
      case "$owner" in
        grok*) sleep 5 ;;
        *) break ;;
      esac
    done
    owner=$(/usr/local/bin/gpu-owner-ctl status 2>/dev/null || true)
    echo "OWNER_AFTER_WAIT $owner" >> "$LOG"
    case "$owner" in
      grok*)
        kill_isolated KILL
        sleep 2
        "$HOME/bin/bench-gpu" free --resume >> "$LOG" 2>&1 || true
        ;;
    esac
    for _ in $(seq 1 40); do
      h=$(curl -s -m 3 http://10.0.0.20:8040/health || true)
      if echo "$h" | grep -q '"loaded": true'; then
        mile "HEALTH_OK $h"
        systemctl --user start qwen4-play >> "$LOG" 2>&1 || true
        p=$(curl -s -m 3 http://10.0.0.20:8041/health || true)
        mile "PLAY $p"
        date +%s > "$DONE"
        exit 0
      fi
      sleep 3
    done
    mile "HEALTH_NOT_BACK retry bench-serve"
    "$HOME/bin/bench-serve" on >> "$LOG" 2>&1 || true
    sleep 10
    h=$(curl -s -m 3 http://10.0.0.20:8040/health || true)
    mile "HEALTH_FINAL $h"
    systemctl --user start qwen4-play >> "$LOG" 2>&1 || true
    p=$(curl -s -m 3 http://10.0.0.20:8041/health || true)
    mile "PLAY $p"
    date +%s > "$DONE"
    echo "$h" | grep -q '"loaded": true' && exit 0 || exit 1
  fi
  sleep 5
done
mile "WINDOW_DONE clean"
exit 0
