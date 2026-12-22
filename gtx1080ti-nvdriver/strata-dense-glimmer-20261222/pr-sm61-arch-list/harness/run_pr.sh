#!/bin/bash
# Card 0 only. Stops only the user unit qwen4-play. Never calls bench-gpu take, never touches
# llama-qwen4.service, card 1, port 8040 or the production Strata install.
# A: shipped 0.1.90 cuda12 binary (expected to fail). B: package built from the PR branch.
set -u
B=/home/dino/engines/strata-glimmer-pr
H=$B/harness
OLD=/home/dino/engines/strata-0238
PY=/home/dino/engines/strata-venv/bin/python
MODEL=/home/dino/models/muse-glimmer15/gsq/Muse-Glimmer-1.5-30B-GSQ-RCO-IQ2_XS.gguf
PKG=$(cat $H/PKG_DIR)
export GLIMMER_BIN=$PKG/strata-glimmer
export XDG_RUNTIME_DIR=/run/user/1000
export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus
export TZ=America/Los_Angeles
export PYTHONUNBUFFERED=1
MILE=$H/milestones.log
LAUNCH="sudo -n /usr/bin/python3 /home/dino/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --user 1000:1000 --"
rm -f $H/STOP $H/WINDOW_DONE
date +%s > $H/START

kill_ours() {
  local d exe
  for d in /proc/[0-9]*; do
    exe=$(readlink "$d/exe" 2>/dev/null || true)
    case "$exe" in
      $B/*|$OLD/engine/strata-glimmer) sudo -n kill "-$1" "${d#/proc/}" 2>/dev/null || true ;;
    esac
  done
}

restored=0
restore() {
  [[ "$restored" -eq 1 ]] && return
  restored=1
  echo "$(date -Is) RESTORE begin" | tee -a "$MILE"
  kill_ours TERM; sleep 2; kill_ours KILL
  [[ -n "${WD:-}" ]] && kill "$WD" 2>/dev/null
  "$HOME/bin/bench-fan" off >> "$H/restore.log" 2>&1 || true
  systemctl --user start qwen4-play >> "$H/restore.log" 2>&1 || true
  p=""
  for _ in $(seq 1 60); do
    p=$(curl -s -m 3 http://10.0.0.20:8041/health || true)
    echo "$p" | grep -q "ok" && break
    systemctl --user start qwen4-play >> "$H/restore.log" 2>&1 || true
    sleep 3
  done
  h=$(curl -s -m 3 http://10.0.0.20:8040/health || true)
  echo "$h" > "$H/health-8040-after.txt"; echo "$p" > "$H/health-8041-after.txt"
  sha256sum /home/dino/engines/strata/build-q4lite/strata > "$H/sha-after.txt"
  sudo -n dmesg -T 2>/dev/null | grep -E "Xid|NVRM:" | tail -40 > "$H/xid-after.txt" || true
  echo $(( $(date +%s) - $(cat $H/START) )) > "$H/PLAY_DOWNTIME_SEC"
  echo "$(date -Is) RESTORE 8040=$h 8041=$p play_down_s=$(cat $H/PLAY_DOWNTIME_SEC)" | tee -a "$MILE"
  date +%s > "$H/WINDOW_DONE"
}
trap restore EXIT
trap "exit 143" TERM INT

echo "PHASE0 $(date -Is) pkg=$PKG" | tee -a "$MILE"
sha256sum /home/dino/engines/strata/build-q4lite/strata | tee "$H/sha-before.txt"
sha256sum $GLIMMER_BIN $OLD/engine/strata-glimmer | tee "$H/sha-glimmer.txt"
curl -s -m 3 http://10.0.0.20:8040/health | tee "$H/health-8040-before.txt"; echo
curl -s -m 3 http://10.0.0.20:8041/health | tee "$H/health-8041-before.txt"; echo
sudo -n dmesg -T 2>/dev/null | grep -E "Xid|NVRM:" | tail -40 > "$H/xid-before.txt" || true
/usr/local/bin/gpu-owner-ctl status | tee "$H/owner-before.txt"
"$PY" "$H/bench.py" --self-test > "$H/self-test.txt" 2>&1 || { echo "FAILED self-test" | tee -a "$MILE"; tail -5 "$H/self-test.txt"; exit 1; }

echo "PLAY_STOP $(date -Is)" | tee -a "$MILE"
systemctl --user stop qwen4-play || true
sleep 2
"$HOME/bin/bench-fan" on >> "$H/restore.log" 2>&1 || true
h=$(curl -s -m 3 http://10.0.0.20:8040/health || true)
echo "$h" | tee "$H/health-8040-after-play-stop.txt"
echo "$h" | grep -q "\"loaded\": true" || { echo "FAILED production dropped when play stopped" | tee -a "$MILE"; exit 1; }

# 85 C watchdog on both cards: stop our processes only.
( while sleep 5; do
    a=$(cat /sys/class/hwmon/hwmon2/temp1_input 2>/dev/null || echo 0)
    b=$(cat /sys/class/hwmon/hwmon3/temp1_input 2>/dev/null || echo 0)
    if [[ "$a" -gt 85000 || "$b" -gt 85000 ]]; then echo "$(date -Is) HOT $a $b" >> "$MILE"; touch $H/STOP; kill_ours TERM; fi
  done ) & WD=$!

probe() {  # name, binary, library path
  local out=$B/runs/$1; mkdir -p "$out"
  echo "PROBE $1 $(date -Is)" | tee -a "$MILE"
  echo "$2 --model $MODEL --ctx 4096 --max-tokens 1 --ids 200000 --no-tc16" > "$out/cmd.txt"
  $LAUNCH /bin/bash -c "export CUDA_DEVICE_ORDER=PCI_BUS_ID LD_LIBRARY_PATH=$3; timeout 100 $2 --model $MODEL --ctx 4096 --max-tokens 1 --ids 200000 --no-tc16" > "$out/stdout.txt" 2> "$out/stderr.txt"
  echo "PROBE_RC $1 $? $(date -Is)" | tee -a "$MILE" | tee "$out/rc.txt"
  grep -a -E "^\[glimmer\] ready|device bytes|^FAIL|^T |^DONE|^OK|tok/s" "$out/stdout.txt" "$out/stderr.txt" | tail -12 | tee -a "$MILE"
}
probe A-shipped $OLD/engine/strata-glimmer "$OLD/engine:/home/dino/cuda-12.9/targets/x86_64-linux/lib:/home/dino/cuda-12.9/lib64:/home/dino/llama/libs"
probe B-pr $GLIMMER_BIN "$PKG"

if [[ -x $B/build-ut61/glimmer_unit_tests ]]; then
  out=$B/runs/unit-tests; mkdir -p $out
  echo "UNIT $(date -Is)" | tee -a "$MILE"
  $LAUNCH /bin/bash -c "export CUDA_DEVICE_ORDER=PCI_BUS_ID LD_LIBRARY_PATH=/home/dino/cuda-12.9/targets/x86_64-linux/lib:/home/dino/cuda-12.9/lib64; timeout 420 $B/build-ut61/glimmer_unit_tests" > "$out/stdout.txt" 2> "$out/stderr.txt"
  echo "UNIT_RC $? $(date -Is)" | tee -a "$MILE" | tee "$out/rc.txt"
  grep -a -v "planned\]" "$out/stdout.txt" | tail -8 | tee -a "$MILE"
fi

echo "SMOKE $(date -Is)" | tee -a "$MILE"
"$PY" "$H/bench.py" --smoke --gpus 1 --draft 0 --ctx 8192 --out "$B/runs/smoke" || { echo "SMOKE_FAIL $(date -Is)" | tee -a "$MILE"; exit 1; }
echo "MEASURE $(date -Is)" | tee -a "$MILE"
"$PY" "$H/bench.py" --gpus 1 --draft 0 --ctx 32768 --deadline $(( $(cat $H/START) + 33*60 )) --out "$B/runs/pr-1card" || echo "MEASURE_RC $?" | tee -a "$MILE"
h=$(curl -s -m 3 http://10.0.0.20:8040/health || true)
echo "END health=$h" | tee -a "$MILE"
echo "DONE $(date -Is)" | tee -a "$MILE"
