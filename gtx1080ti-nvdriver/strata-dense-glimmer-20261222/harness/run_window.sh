#!/bin/bash
# Phase A: card 0 only. Does NOT call bench-gpu take, so production on card 1 / port 8040 stays up.
# Phase B: bench-gpu take grok glimmer, both cards, hard stop so restore fits in 15 min.
# Deviation from "bench-gpu take for card 0": that command stops llama-qwen4.service too.
set -u
BASE=/home/dino/engines/strata-0238
H=$BASE/harness
PY=/home/dino/engines/strata-venv/bin/python
export XDG_RUNTIME_DIR=/run/user/1000
export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus
export TZ=America/Los_Angeles
export PYTHONUNBUFFERED=1

STATUS=$H/STATUS
MILE=$H/milestones.log
mkdir -p "$H" "$BASE/runs"
echo $$ > "$H/run.pid"
date +%s > "$H/TAKE_STAMP"
echo "RUNNING" > "$STATUS"
rm -f "$H/WINDOW_DONE" "$H/STOP"

restored=0
restore() {
  [[ "$restored" -eq 1 ]] && return
  restored=1
  echo "$(date -Is) RESTORE begin" | tee -a "$MILE"
  # Kill only the isolated glimmer binary.
  for d in /proc/[0-9]*; do
    exe=$(readlink "$d/exe" 2>/dev/null || true)
    if [[ "$exe" == "$BASE/build-sm61/strata-glimmer" ]]; then
      sudo -n kill -TERM "${d#/proc/}" 2>/dev/null || true
    fi
  done
  sleep 1
  owner=$(/usr/local/bin/gpu-owner-ctl status 2>/dev/null || true)
  unit=$(systemctl is-active llama-qwen4.service 2>/dev/null || true)
  echo "$(date -Is) RESTORE owner='$owner' unit=$unit" | tee -a "$MILE"
  if [[ "$owner" == grok* ]]; then
    "$HOME/bin/bench-gpu" free --resume >> "$H/restore.log" 2>&1 || true
  elif [[ "$unit" != active ]]; then
    "$HOME/bin/bench-serve" on >> "$H/restore.log" 2>&1 || true
  else
    "$HOME/bin/bench-fan" off >> "$H/restore.log" 2>&1 || true
  fi
  systemctl --user start qwen4-play >> "$H/restore.log" 2>&1 || true
  h=""
  for _ in $(seq 1 90); do
    h=$(curl -s -m 3 http://10.0.0.20:8040/health || true)
    echo "$h" | grep -q '"loaded": true' && break
    sleep 2
  done
  p=""
  for _ in $(seq 1 40); do
    p=$(curl -s -m 3 http://10.0.0.20:8041/health || true)
    echo "$p" | grep -q '"status"' && break
    systemctl --user start qwen4-play >> "$H/restore.log" 2>&1 || true
    sleep 2
  done
  echo "$h" > "$H/health-8040-after.txt"
  echo "$p" > "$H/health-8041-after.txt"
  sha256sum /home/dino/engines/strata/build-q4lite/strata > "$H/sha-after.txt"
  now=$(date +%s)
  if [[ -f "$H/PROD_DOWN_START" ]]; then
    echo $((now - $(cat "$H/PROD_DOWN_START"))) > "$H/PROD_DOWNTIME_SEC"
  else
    echo 0 > "$H/PROD_DOWNTIME_SEC"
  fi
  if [[ -f "$H/PLAY_DOWN_START" ]]; then
    echo $((now - $(cat "$H/PLAY_DOWN_START"))) > "$H/PLAY_DOWNTIME_SEC"
  fi
  sudo -n dmesg -T 2>/dev/null | grep -E 'Xid|NVRM:' | tail -40 > "$H/xid-after.txt" || true
  echo "$(date -Is) RESTORE health=$h play=$p downtime=$(cat "$H/PROD_DOWNTIME_SEC" 2>/dev/null)" | tee -a "$MILE"
  date +%s > "$H/WINDOW_DONE"
}
trap restore EXIT

echo "PHASE0 sha and xid $(date -Is)" | tee -a "$MILE"
sha256sum /home/dino/engines/strata/build-q4lite/strata | tee "$H/sha-before.txt"
curl -s -m 3 http://10.0.0.20:8040/health | tee "$H/health-8040-before.txt"
echo
curl -s -m 3 http://10.0.0.20:8041/health | tee "$H/health-8041-before.txt"
echo
sudo -n dmesg -T 2>/dev/null | grep -E 'Xid|NVRM:' | tail -40 > "$H/xid-before.txt" || true
/usr/local/bin/gpu-owner-ctl status | tee "$H/owner-before.txt"

echo "SELF_TEST $(date -Is)" | tee -a "$MILE"
if ! "$PY" "$H/bench.py" --self-test > "$H/self-test.txt" 2>&1; then
  echo "FAILED self-test" > "$STATUS"
  cat "$H/self-test.txt" | tee -a "$MILE"
  exit 1
fi
tail -5 "$H/self-test.txt" | tee -a "$MILE"

echo "PLAY_STOP $(date -Is)" | tee -a "$MILE"
date +%s > "$H/PLAY_DOWN_START"
systemctl --user stop qwen4-play || true
sleep 1
"$HOME/bin/bench-fan" on >> "$H/restore.log" 2>&1 || true
# Confirm production still loaded after play stop.
h=$(curl -s -m 3 http://10.0.0.20:8040/health || true)
echo "$h" | tee "$H/health-8040-after-play-stop.txt"
echo "$h" | grep -q '"loaded": true' || { echo "FAILED production dropped when play stopped" > "$STATUS"; exit 1; }

echo "SMOKE $(date -Is)" | tee -a "$MILE"
echo "SMOKE" > "$STATUS"
if ! "$PY" "$H/bench.py" --smoke --gpus 1 --draft 0 --ctx 8192 --out "$BASE/runs/smoke"; then
  echo "FAILED smoke" > "$STATUS"
  echo "SMOKE_FAIL $(date -Is)" | tee -a "$MILE"
  exit 1
fi
echo "SMOKE_OK $(date -Is)" | tee -a "$MILE"
echo "PHASE_A" > "$STATUS"

echo "PHASE_A draft off $(date -Is)" | tee -a "$MILE"
"$PY" "$H/bench.py" --gpus 1 --draft 0 --ctx 32768 --out "$BASE/runs/a-off" || echo "A_OFF_RC $?" | tee -a "$MILE"
h=$(curl -s -m 3 http://10.0.0.20:8040/health || true)
echo "MID_A health=$h" | tee -a "$MILE"

echo "PHASE_A draft on $(date -Is)" | tee -a "$MILE"
"$PY" "$H/bench.py" --gpus 1 --draft 1 --ctx 32768 --out "$BASE/runs/a-on" || echo "A_ON_RC $?" | tee -a "$MILE"
h=$(curl -s -m 3 http://10.0.0.20:8040/health || true)
echo "END_A health=$h" | tee -a "$MILE"
echo "$h" > "$H/health-8040-end-phase-a.txt"

echo "PHASE_B $(date -Is)" | tee -a "$MILE"
echo "PHASE_B" > "$STATUS"
date +%s > "$H/PROD_DOWN_START"
if ! "$HOME/bin/bench-gpu" take grok glimmer | tee "$H/take.txt"; then
  echo "FAILED take" > "$STATUS"
  exit 1
fi
# 11 min of measurements so restore still lands inside 15 min of production downtime.
deadline=$(( $(date +%s) + 11 * 60 ))
echo "$deadline" > "$H/PHASE_B_DEADLINE"
echo "PHASE_B deadline $(date -Is -d @$deadline) $(date -Is)" | tee -a "$MILE"

echo "PHASE_B draft off $(date -Is)" | tee -a "$MILE"
"$PY" "$H/bench.py" --gpus 2 --draft 0 --ctx 32768 --deadline "$deadline" --out "$BASE/runs/b-off" || echo "B_OFF_RC $?" | tee -a "$MILE"

echo "PHASE_B draft on $(date -Is)" | tee -a "$MILE"
"$PY" "$H/bench.py" --gpus 2 --draft 1 --ctx 32768 --deadline "$deadline" --out "$BASE/runs/b-on" || echo "B_ON_RC $?" | tee -a "$MILE"

echo "DONE $(date -Is)" | tee -a "$MILE"
echo "DONE" > "$STATUS"
exit 0
