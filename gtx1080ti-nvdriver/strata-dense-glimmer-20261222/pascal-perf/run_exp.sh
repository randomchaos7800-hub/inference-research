#!/bin/bash
# Card 0 only. Runs one-shot strata-glimmer experiments listed in a plan file, then restores qwen4-play.
# Plan line: name|BIN|ENV assignments (space separated, may be empty)|engine args
set -u
PLAN=$1
B=/home/dino/engines/strata-glimmer-pr; H=$B/harness
MODEL=/home/dino/models/muse-glimmer15/gsq/Muse-Glimmer-1.5-30B-GSQ-RCO-IQ2_XS.gguf
DRAFT=/home/dino/models/muse-glimmer15/gsq/dflash-Muse-Glimmer-1.5-30B-Q4_K.gguf
PKG=$(cat $H/PKG_DIR)
export XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus TZ=America/Los_Angeles
MILE=$H/milestones.log
LAUNCH="sudo -n /usr/bin/python3 /home/dino/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --user 1000:1000 --"
t0=$(date +%s)
kill_ours() { local d exe; for d in /proc/[0-9]*; do exe=$(readlink "$d/exe" 2>/dev/null || true); case "$exe" in $B/*/strata-glimmer|$B/exp/gemmbench) sudo -n kill "-$1" "${d#/proc/}" 2>/dev/null || true ;; esac; done; }
restore() {
  kill_ours TERM; sleep 1; kill_ours KILL; [[ -n "${WD:-}" ]] && kill "$WD" 2>/dev/null
  "$HOME/bin/bench-fan" off >/dev/null 2>&1 || true
  rm -f $HOME/.local/state/qwen4-play.disabled
  systemctl --user start qwen4-play
  for _ in $(seq 1 60); do curl -s -m 3 http://10.0.0.20:8041/health | grep -q ok && break; sleep 3; systemctl --user start qwen4-play; done
  echo "$(date -Is) EXP_RESTORE $(basename $PLAN) 8041=$(curl -s -m 3 http://10.0.0.20:8041/health) 8040=$(curl -s -m 3 http://10.0.0.20:8040/health | cut -c1-60) sha=$(sha256sum /home/dino/engines/strata/build-q4lite/strata | cut -c1-12) play_down_s=$(( $(date +%s) - t0 ))" | tee -a $MILE
}
trap restore EXIT; trap "exit 143" TERM INT
echo "$(date -Is) EXP_START $(basename $PLAN)" | tee -a $MILE
# qwen4-play-watch.timer restarts the play unit every 15 to 30 s unless this flag exists.
touch $HOME/.local/state/qwen4-play.disabled
systemctl --user stop qwen4-play; sleep 2
"$HOME/bin/bench-fan" on >/dev/null 2>&1 || true
curl -s -m 3 http://10.0.0.20:8040/health | grep -q "\"loaded\": true" || { echo "FAILED production not loaded" | tee -a $MILE; exit 1; }
( while sleep 5; do a=$(cat /sys/class/hwmon/hwmon2/temp1_input 2>/dev/null || echo 0); if [[ "$a" -gt 85000 ]]; then echo "$(date -Is) HOT $a" >> $MILE; kill_ours TERM; fi; done ) & WD=$!
while IFS="|" read -r name bin envs args; do
  [[ -z "$name" || "$name" == \#* ]] && continue
  out=$B/exp/$name; mkdir -p $out
  [[ "$bin" == PKG ]] && { bin=$PKG/strata-glimmer; lib=$PKG; } || lib=$PKG:/home/dino/cuda-12.9/targets/x86_64-linux/lib
  args=${args//@MODEL/$MODEL}; args=${args//@DRAFT/$DRAFT}; args=${args//@EXP/$B/exp}
  echo "$envs $bin $args" > $out/cmd.txt
  $LAUNCH /bin/bash -c "export CUDA_DEVICE_ORDER=PCI_BUS_ID LD_LIBRARY_PATH=$lib $envs; timeout 300 $bin $args" 2> $out/stderr.txt | grep -a -v "planned\]\|^      \|^Mode:\|^Staging" > $out/stdout.txt
  echo "$(date -Is) EXP $name rc=${PIPESTATUS[0]} $(grep -a "tok_s=" $out/stdout.txt | tail -1 | cut -c1-160)" | tee -a $MILE
done < $PLAN
