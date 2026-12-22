#!/bin/bash
# win.sh NAME COMMAND...   Card 0 only. Holds qwen4-play off, runs COMMAND, restores. Use under flock ~/engines/card0.flock.
set -u
NAME=$1; shift
B=/home/dino/engines/strata-glimmer-pr; H=$B/harness; MILE=$H/milestones.log
export XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus TZ=America/Los_Angeles
t0=$(date +%s)
kill_ours() { local d exe; for d in /proc/[0-9]*; do exe=$(readlink "$d/exe" 2>/dev/null || true); case "$exe" in $B/*/strata-glimmer|$B/exp/gemmbench) sudo -n kill "-$1" "${d#/proc/}" 2>/dev/null || true ;; esac; done; }
restore() {
  kill_ours TERM; sleep 1; kill_ours KILL; [[ -n "${WD:-}" ]] && kill "$WD" 2>/dev/null
  "$HOME/bin/bench-fan" off >/dev/null 2>&1 || true
  rm -f $HOME/.local/state/qwen4-play.disabled
  systemctl --user start qwen4-play
  for _ in $(seq 1 60); do curl -s -m 3 http://10.0.0.20:8041/health | grep -q ok && break; sleep 3; systemctl --user start qwen4-play; done
  echo "$(date -Is) WIN_RESTORE $NAME 8041=$(curl -s -m 3 http://10.0.0.20:8041/health) 8040=$(curl -s -m 3 http://10.0.0.20:8040/health | cut -c1-60) sha=$(sha256sum /home/dino/engines/strata/build-q4lite/strata | cut -c1-12) play_down_s=$(( $(date +%s) - t0 ))" | tee -a $MILE
}
trap restore EXIT; trap "exit 143" TERM INT
echo "$(date -Is) WIN_START $NAME" | tee -a $MILE
touch $HOME/.local/state/qwen4-play.disabled
systemctl --user stop qwen4-play; sleep 2
"$HOME/bin/bench-fan" on >/dev/null 2>&1 || true
curl -s -m 3 http://10.0.0.20:8040/health | grep -q "\"loaded\": true" || { echo "FAILED production not loaded" | tee -a $MILE; exit 1; }
( while sleep 5; do a=$(cat /sys/class/hwmon/hwmon2/temp1_input 2>/dev/null || echo 0); if [[ "$a" -gt 85000 ]]; then echo "$(date -Is) HOT $a" >> $MILE; kill_ours TERM; fi; done ) & WD=$!
"$@"
echo "$(date -Is) WIN_CMD_RC $NAME $?" | tee -a $MILE
