#!/bin/bash
# Card 0 only. Same-day ABBA, decode only (warmup + 5 x 256 greedy + sample per arm).
# A = this morning sm_61-only build of 91eb3c22 (build-sm61). B = package built from the PR branch.
set -u
B=/home/dino/engines/strata-glimmer-pr; H=$B/harness; OLD=/home/dino/engines/strata-0238
PY=/home/dino/engines/strata-venv/bin/python
export XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus TZ=America/Los_Angeles PYTHONUNBUFFERED=1 BENCH_DECODE_ONLY=1
MILE=$H/milestones.log
t0=$(date +%s)
kill_ours() { local d exe; for d in /proc/[0-9]*; do exe=$(readlink "$d/exe" 2>/dev/null || true); case "$exe" in $B/*|$OLD/build-sm61/strata-glimmer) sudo -n kill "-$1" "${d#/proc/}" 2>/dev/null || true ;; esac; done; }
restore() {
  kill_ours TERM; sleep 2; kill_ours KILL; [[ -n "${WD:-}" ]] && kill "$WD" 2>/dev/null
  "$HOME/bin/bench-fan" off >> "$H/restore.log" 2>&1 || true
  systemctl --user start qwen4-play
  for _ in $(seq 1 60); do curl -s -m 3 http://10.0.0.20:8041/health | grep -q ok && break; sleep 3; systemctl --user start qwen4-play; done
  sha256sum /home/dino/engines/strata/build-q4lite/strata > "$H/sha-after-abba.txt"
  sudo -n dmesg -T 2>/dev/null | grep -E "Xid|NVRM:" | tail -40 > "$H/xid-after-abba.txt" || true
  echo "$(date -Is) ABBA_RESTORE 8041=$(curl -s -m 3 http://10.0.0.20:8041/health) 8040=$(curl -s -m 3 http://10.0.0.20:8040/health) play_down_s=$(( $(date +%s) - t0 ))" | tee -a $MILE
}
trap restore EXIT; trap "exit 143" TERM INT
echo "$(date -Is) ABBA_START" | tee -a $MILE
systemctl --user stop qwen4-play; sleep 2
"$HOME/bin/bench-fan" on >> "$H/restore.log" 2>&1 || true
curl -s -m 3 http://10.0.0.20:8040/health | grep -q "\"loaded\": true" || { echo "FAILED production not loaded" | tee -a $MILE; exit 1; }
( while sleep 5; do a=$(cat /sys/class/hwmon/hwmon2/temp1_input 2>/dev/null || echo 0); b=$(cat /sys/class/hwmon/hwmon3/temp1_input 2>/dev/null || echo 0); if [[ "$a" -gt 85000 || "$b" -gt 85000 ]]; then echo "$(date -Is) HOT $a $b" >> $MILE; touch $H/STOP; kill_ours TERM; fi; done ) & WD=$!
arm() {
  echo "$(date -Is) ARM $1" | tee -a $MILE
  if [[ "$1" == A* ]]; then
    GLIMMER_WRAP=$OLD/harness/glimmer-wrap.sh GLIMMER_BIN=$OLD/build-sm61/strata-glimmer BENCH_NOTE="A: sm_61-only local build of 91eb3c22 (build-sm61), same-day ABBA" "$PY" $H/bench.py --gpus 1 --draft 0 --ctx 32768 --out $B/runs/abba-$1 || echo "ARM_RC $1 $?" | tee -a $MILE
  else
    GLIMMER_BIN=$(cat $H/PKG_DIR)/strata-glimmer BENCH_NOTE="B: package built from PR branch c3c63875a (cuda12 list with sm_61), same-day ABBA" "$PY" $H/bench.py --gpus 1 --draft 0 --ctx 32768 --out $B/runs/abba-$1 || echo "ARM_RC $1 $?" | tee -a $MILE
  fi
}
arm A1; arm B1; arm B2; arm A2
echo "$(date -Is) ABBA_DONE" | tee -a $MILE
