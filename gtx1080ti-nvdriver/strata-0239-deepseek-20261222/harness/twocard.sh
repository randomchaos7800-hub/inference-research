#!/bin/bash
# Two-card run: production (llama-qwen4, card 1, port 8040) is DOWN for this window. Hard budget: 15 minutes from take to resume.
# Usage: flock ~/engines/card0.flock harness/twocard.sh NAME STEPS -- engine args
set -u
B=/home/dino/engines/strata-0239-dsv41; H=$B/harness; MILE=$H/milestones.log; NAME=$1; STEPS=$2; shift 3
export XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus TZ=America/Los_Angeles PYTHONUNBUFFERED=1
BIN=${DSV41_BIN:-$B/pkg-dsv41/strata-dsv41}; LIB=${DSV41_LIB:-$B/pkg-dsv41}
M=/home/dino/models/dsv41-1214-gsq/DeepSeek-V4.1-Flash-1214-GSQ-RCO-IQ1_S-00001-of-00005.gguf
kill_ours() { local d exe; for d in /proc/[0-9]*; do exe=$(readlink "$d/exe" 2>/dev/null || true); case "$exe" in $B/*/strata-dsv41|$B/*/ds4_q10_cuda_test) sudo -n kill "-$1" "${d#/proc/}" 2>/dev/null || true ;; esac; done; }
restored=0
restore() {
  [[ $restored -eq 1 ]] && return; restored=1
  kill_ours TERM; sleep 2; kill_ours KILL; [[ -n "${WD:-}" ]] && kill "$WD" 2>/dev/null
  rm -f $HOME/.local/state/qwen4-play.disabled
  owner=$(/usr/local/bin/gpu-owner-ctl status)
  if [[ "$owner" == fable* ]]; then "$HOME/bin/bench-gpu" free --resume >> $H/twocard-restore.log 2>&1; else "$HOME/bin/bench-serve" on >> $H/twocard-restore.log 2>&1; fi
  for _ in $(seq 1 120); do curl -s -m 3 http://<lan-ip>:8040/health | grep -q '"loaded": true' && break; sleep 2; done
  t1=$(date +%s)
  echo "$(date -Is) TWOCARD_PROD_BACK $NAME 8040=$(curl -s -m 3 http://<lan-ip>:8040/health | cut -c1-200) prod_down_s=$(( t1 - t0 ))" | tee -a $MILE
  systemctl --user start qwen4-play
  for _ in $(seq 1 60); do curl -s -m 3 http://<lan-ip>:8041/health | grep -q ok && break; sleep 3; systemctl --user start qwen4-play; done
  echo "$(date -Is) TWOCARD_RESTORE $NAME 8041=$(curl -s -m 3 http://<lan-ip>:8041/health) owner=$(/usr/local/bin/gpu-owner-ctl status) prod_sha=$(sha256sum /home/dino/engines/strata/build-q4lite/strata | cut -c1-12) xid=$(sudo -n dmesg | grep -c -E 'Xid|NVRM:') play_down_s=$(( $(date +%s) - t0 ))" | tee -a $MILE
}
trap restore EXIT; trap "exit 143" TERM INT
echo "$(date -Is) TWOCARD_START $NAME xid=$(sudo -n dmesg | grep -c -E 'Xid|NVRM:') owner=$(/usr/local/bin/gpu-owner-ctl status)" | tee -a $MILE
touch $HOME/.local/state/qwen4-play.disabled
t0=$(date +%s)
"$HOME/bin/bench-gpu" take fable dsv41-2card 2>&1 | tee -a $MILE || { echo "take failed" | tee -a $MILE; exit 1; }
[[ "$(/usr/local/bin/gpu-owner-ctl status)" == fable* ]] || { echo "take did not give us the GPU" | tee -a $MILE; exit 1; }
( sleep 690; echo "$(date -Is) TWOCARD_HARD_STOP at 690 s" >> $MILE; kill_ours TERM; sleep 5; kill_ours KILL ) & WD=$!
$B/pkg-control/python/bin/python3 $H/bench.py --bin $BIN --libdir $LIB --gpus 2 --out $B/runs/$NAME --model $M --steps "$STEPS" --ready-timeout 420 --deadline $(( t0 + 570 )) -- "$@"
echo "$(date -Is) TWOCARD_CMD_RC $NAME $?" | tee -a $MILE
