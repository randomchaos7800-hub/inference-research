#!/bin/bash
# Armed before bench-gpu take. Forces free 60 minutes after TAKE_STAMP.
# Pauses the engine if either card passes 85 C, and frees if it stays there 3 minutes.
# Does nothing to production if the stamp never appears.
# Always restarts qwen4-play after a forced free so the TTC playtest is not left down.
set -u
BASE=$HOME/engines/strata-10548-retest
STAMP=$BASE/TAKE_STAMP
DONE=$BASE/WINDOW_DONE
STOP=$BASE/STOP
LOG=$BASE/watchdog.log
echo "ARMED $(date -Is)" >> "$LOG"

restore_play() {
  echo "PLAY_START $(date -Is)" >> "$LOG"
  systemctl --user start qwen4-play >> "$LOG" 2>&1 || true
  for _ in $(seq 1 20); do
    h=$(curl -s -m 3 http://10.0.0.20:8041/health || true)
    if echo "$h" | grep -q '"status":"ok"\|"status": "ok"'; then
      echo "PLAY_OK $(date -Is) $h" >> "$LOG"
      return 0
    fi
    sleep 3
  done
  echo "PLAY_NOT_BACK $(date -Is)" >> "$LOG"
  return 1
}

for _ in $(seq 1 240); do
  [[ -f "$STAMP" ]] && break
  sleep 5
done
if [[ ! -f "$STAMP" ]]; then
  echo "NO_STAMP exit without free $(date -Is)" >> "$LOG"
  exit 0
fi
t0=$(cat "$STAMP")
deadline=$((t0 + 60 * 60))
echo "STAMP $t0 DEADLINE $deadline now $(date +%s) $(date -Is)" >> "$LOG"
hot_since=0
while [[ ! -f "$DONE" ]]; do
  now=$(date +%s)
  tA=$(cat /sys/class/hwmon/hwmon2/temp1_input 2>/dev/null || echo 0)
  tB=$(cat /sys/class/hwmon/hwmon3/temp1_input 2>/dev/null || echo 0)
  if [[ "$tA" -gt 85000 || "$tB" -gt 85000 ]]; then
    echo "HOT g0=$tA g1=$tB $(date -Is)" >> "$LOG"
    for p in $(ps -eo pid,comm | awk '$2 ~ /^strata-nemochon/ || $2 == "ncx" {print $1}'); do
      sudo -n kill -STOP "$p" 2>/dev/null || true
    done
    if [[ "$hot_since" -eq 0 ]]; then hot_since=$now; fi
    if [[ $((now - hot_since)) -gt 180 ]]; then
      echo "HOT_TOO_LONG forcing free $(date -Is)" >> "$LOG"
      deadline=$now
    fi
  elif [[ "$hot_since" -ne 0 ]]; then
    echo "COOL g0=$tA g1=$tB resume $(date -Is)" >> "$LOG"
    for p in $(ps -eo pid,comm | awk '$2 ~ /^strata-nemochon/ || $2 == "ncx" {print $1}'); do
      sudo -n kill -CONT "$p" 2>/dev/null || true
    done
    hot_since=0
  fi
  if [[ "$now" -ge "$deadline" ]]; then
    echo "DEADLINE force free $(date -Is)" >> "$LOG"
    touch "$STOP"
    if [[ -f "$BASE/run.pid" ]]; then
      kill -TERM "$(cat "$BASE/run.pid")" 2>/dev/null || true
    fi
    for p in $(ps -eo pid,comm | awk '$2 ~ /^strata-nemochon/ || $2 == "ncx" {print $1}'); do
      sudo -n kill -TERM "$p" 2>/dev/null || true
    done
    sleep 3
    for p in $(ps -eo pid,stat,comm | awk '$3 ~ /^llama-perplex|^llama-imatrix/ && $2 ~ /^T/ {print $1}'); do
      kill -CONT "$p" 2>/dev/null || true
    done
    owner=$(/usr/local/bin/gpu-owner-ctl status 2>/dev/null || true)
    echo "OWNER $owner" >> "$LOG"
    case "$owner" in
      grok*) "$HOME/bin/bench-gpu" free --resume >> "$LOG" 2>&1 || true ;;
    esac
    ok=""
    for _ in $(seq 1 40); do
      h=$(curl -s -m 3 http://10.0.0.20:8040/health || true)
      if echo "$h" | grep -q '"loaded": true'; then
        echo "HEALTH_OK $(date -Is) $h" >> "$LOG"
        ok="$h"
        break
      fi
      sleep 3
    done
    if [[ -z "$ok" ]]; then
      echo "HEALTH_NOT_BACK $(date -Is) retry bench-serve" >> "$LOG"
      "$HOME/bin/bench-serve" on >> "$LOG" 2>&1 || true
      sleep 20
      h=$(curl -s -m 5 http://10.0.0.20:8040/health || true)
      echo "HEALTH_FINAL $(date -Is) $h" >> "$LOG"
    fi
    restore_play || true
    date +%s > "$DONE"
    exit 0
  fi
  sleep 5
done
echo "WINDOW_DONE clean $(date -Is)" >> "$LOG"
exit 0
