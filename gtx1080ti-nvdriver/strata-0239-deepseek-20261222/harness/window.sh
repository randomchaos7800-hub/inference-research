#!/bin/bash
# Card 0 window: holds qwen4-play off with its .disabled flag, runs the given command, restores. Production (card 1, 8040) untouched.
# Call under: flock ~/engines/card0.flock harness/window.sh NAME cmd...
set -u
B=/home/dino/engines/strata-0239-dsv41; H=$B/harness; MILE=$H/milestones.log; NAME=$1; shift
export XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus TZ=America/Los_Angeles PYTHONUNBUFFERED=1
t0=$(date +%s)
kill_ours() { local d exe; for d in /proc/[0-9]*; do exe=$(readlink "$d/exe" 2>/dev/null || true); case "$exe" in $B/*/strata-dsv41|$B/*/ds4_q10_cuda_test) sudo -n kill "-$1" "${d#/proc/}" 2>/dev/null || true ;; esac; done; }
restore() {
  kill_ours TERM; sleep 2; kill_ours KILL; [[ -n "${WD:-}" ]] && kill "$WD" 2>/dev/null
  "$HOME/bin/bench-fan" off >/dev/null 2>&1 || true
  if [[ -n "${KEEP_OFF:-}" ]]; then echo "$(date -Is) WIN_RESTORE $NAME card 0 not healthy: qwen4-play left held off (.disabled flag kept) so it does not crash-loop" | tee -a $MILE; return; fi
  rm -f $HOME/.local/state/qwen4-play.disabled
  systemctl --user start qwen4-play
  for _ in $(seq 1 60); do curl -s -m 3 http://<lan-ip>:8041/health | grep -q ok && break; sleep 3; systemctl --user start qwen4-play; done
  echo "$(date -Is) WIN_RESTORE $NAME 8041=$(curl -s -m 3 http://<lan-ip>:8041/health) 8040=$(curl -s -m 3 http://<lan-ip>:8040/health | cut -c1-60) prod_sha=$(sha256sum /home/dino/engines/strata/build-q4lite/strata | cut -c1-12) xid=$(sudo -n dmesg | grep -c -E 'Xid|NVRM:') play_down_s=$(( $(date +%s) - t0 ))" | tee -a $MILE
}
trap restore EXIT; trap "exit 143" TERM INT
echo "$(date -Is) WIN_START $NAME xid=$(sudo -n dmesg | grep -c -E 'Xid|NVRM:') owner=$(/usr/local/bin/gpu-owner-ctl status)" | tee -a $MILE
touch $HOME/.local/state/qwen4-play.disabled
systemctl --user stop qwen4-play; sleep 2
"$HOME/bin/bench-fan" on >/dev/null 2>&1 || true
curl -s -m 3 http://<lan-ip>:8040/health | grep -q "\"loaded\": true" || { echo "FAILED production not loaded" | tee -a $MILE; exit 1; }
# Card 0 must answer a plain CUDA probe before anything is loaded on it (nothing else is on the card at this point).
probe=$(sudo -n /usr/bin/python3 /home/dino/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --user 1000:1000 -- /usr/bin/timeout -s KILL 25 /home/dino/engines/strata-0238/harness/meminfo-wrap.sh 2>/dev/null | grep "^gpu 0")
echo "$(date -Is) WIN_PROBE $NAME $probe" | tee -a $MILE
[[ "$probe" == *"err=0" ]] || { echo "$(date -Is) CARD0_NOT_HEALTHY $NAME (wedged: needs a bench reboot, which is home 1 s call)" | tee -a $MILE; KEEP_OFF=1; exit 3; }
( while sleep 5; do a=$(cat /sys/class/hwmon/hwmon2/temp1_input 2>/dev/null || echo 0); if [[ "$a" -gt 86000 ]]; then echo "$(date -Is) HOT $a" >> $MILE; kill_ours TERM; fi
    curl -s -m 3 http://<lan-ip>:8040/health | grep -q "\"loaded\": true" || { echo "$(date -Is) PROD_NOT_LOADED" >> $MILE; }; done ) & WD=$!
"$@"; rc=$?
echo "$(date -Is) WIN_CMD_RC $NAME $rc" | tee -a $MILE
exit $rc
