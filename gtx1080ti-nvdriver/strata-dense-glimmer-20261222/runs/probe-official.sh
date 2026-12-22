#!/bin/bash
# Probe the SHIPPED 0.1.90 cuda12 binary on card 0 only. Production on card 1 stays up.
set -u
export XDG_RUNTIME_DIR=/run/user/1000
export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus
export TZ=America/Los_Angeles
BASE=/home/dino/engines/strata-0238
OUT=$BASE/runs/official-probe
mkdir -p "$OUT"
LOG=$OUT/probe.log
exec > >(tee -a "$LOG") 2>&1
echo "PROBE_START $(date -Is)"
curl -s -m 3 http://10.0.0.20:8040/health | tee "$OUT/health-before.txt"
echo
sha256sum /home/dino/engines/strata/build-q4lite/strata | tee "$OUT/sha-before.txt"
systemctl --user stop qwen4-play || true
sleep 2
echo "PLAY_AFTER_STOP $(systemctl --user is-active qwen4-play || true)"
echo "8041 $(curl -s -m 2 http://10.0.0.20:8041/health || true)"
sudo -n dmesg -T 2>/dev/null | grep -E "Xid|NVRM:" | tail -20 > "$OUT/xid-before.txt" || true
MODEL=/home/dino/models/muse-glimmer15/gsq/Muse-Glimmer-1.5-30B-GSQ-RCO-IQ2_XS.gguf
ENG=$BASE/engine/strata-glimmer
LIBS=$BASE/engine:/home/dino/cuda-12.9/targets/x86_64-linux/lib:/home/dino/cuda-12.9/lib64:/home/dino/llama/libs
echo "LAUNCH $(date -Is)"
sudo -n /usr/bin/python3 /home/dino/nvdriver/tools/rmapi_namespace_launcher.py \
  --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --user 1000:1000 -- \
  /bin/bash -c "export LD_LIBRARY_PATH=$LIBS; timeout 100 $ENG --model $MODEL --ctx 4096 --max-tokens 1 --ids 200000 --no-tc16" \
  > "$OUT/stdout.txt" 2> "$OUT/stderr.txt"
echo "LAUNCH_RC $? $(date -Is)"
echo "==== STDOUT ===="
cat "$OUT/stdout.txt"
echo "==== STDERR TAIL ===="
tail -80 "$OUT/stderr.txt"
sudo -n dmesg -T 2>/dev/null | grep -E "Xid|NVRM:" | tail -20 > "$OUT/xid-after.txt" || true
echo "8040 $(curl -s -m 3 http://10.0.0.20:8040/health || true)"
systemctl --user start qwen4-play || true
for i in 1 2 3 4 5 6 7 8 9 10; do
  p=$(curl -s -m 3 http://10.0.0.20:8041/health || true)
  echo "$p" | grep -q "ok" && { echo "PLAY_BACK $p"; break; }
  sleep 3
done
echo "8040_FINAL $(curl -s -m 3 http://10.0.0.20:8040/health || true)"
echo "SHA_AFTER $(sha256sum /home/dino/engines/strata/build-q4lite/strata)"
echo "PROBE_DONE $(date -Is)"
