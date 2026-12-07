#!/bin/bash
set -euo pipefail
LABEL=$1
MODEL=$2
shift 2
OUT_DIR=$HOME/nvdriver-logs/run7
MNT=$(sudo -n podman image mount ghcr.io/ggml-org/llama.cpp:light-cuda)
HWMON=""
for d in /sys/class/hwmon/hwmon*; do
  if [ "$(cat "$d/name" 2>/dev/null || true)" = "nvdriver" ]; then
    HWMON="$d"
    break
  fi
done
echo "HWMON=$HWMON" > "$OUT_DIR/$LABEL.hwmon.log"

WRAPPER="$OUT_DIR/.run_llama_bench.sh"
cat << WEOF > "$WRAPPER"
#!/bin/bash
export LD_LIBRARY_PATH="$MNT/app:$MNT/usr/local/cuda-12.8/targets/x86_64-linux/lib:/home/dino/llama/libs"
exec "$MNT/app/llama" bench -m "$MODEL" -p 512 -n 128 -r 3 -ngl 99 "\$@"
WEOF
chmod +x "$WRAPPER"

cd "$HOME/nvdriver"
sudo -n timeout 300 python3 tools/rmapi_namespace_launcher.py \
  --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 \
  --bdf 0=0000:01:00.0 \
  -- "$WRAPPER" "$@" > "$OUT_DIR/$LABEL.txt" 2>&1 &
BENCH_PID=$!

OVERHEAT=0
while kill -0 "$BENCH_PID" 2>/dev/null; do
  if [ -n "$HWMON" ]; then
    TS=$(date +%H:%M:%S)
    GPC=$(cat "$HWMON/gpc_clock_mhz" 2>/dev/null || echo NA)
    MEM=$(cat "$HWMON/mem_clock_mhz" 2>/dev/null || echo NA)
    VOLT=$(cat "$HWMON/in0_input" 2>/dev/null || echo NA)
    PWR=$(cat "$HWMON/power1_average" 2>/dev/null || echo NA)
    TEMP=$(cat "$HWMON/temp1_input" 2>/dev/null || echo 0)
    GUTIL=$(cat "$HWMON/gpu_util_pct" 2>/dev/null || echo NA)
    MUTIL=$(cat "$HWMON/mem_util_pct" 2>/dev/null || echo NA)
    echo "$TS gpc=${GPC}MHz mem=${MEM}MHz volt=${VOLT}mV pwr=${PWR}uW temp=${TEMP}mC gutil=${GUTIL}% mutil=${MUTIL}%" >> "$OUT_DIR/$LABEL.hwmon.log"
    if [ "$TEMP" -gt 85000 ] 2>/dev/null; then
      echo "ABORT: temp ${TEMP}mC > 85000mC" >> "$OUT_DIR/$LABEL.hwmon.log"
      sudo -n kill -TERM "$BENCH_PID" 2>/dev/null || true
      OVERHEAT=1
      break
    fi
  fi
  sleep 0.5
done

wait "$BENCH_PID" || RC=$?
RC=${RC:-0}
echo "rc=$RC overheat=$OVERHEAT" >> "$OUT_DIR/$LABEL.txt"
grep -v "planned\|mount(\|^      \|skipped" "$OUT_DIR/$LABEL.txt" | tail -n 30
echo "=== HWMON SUMMARY ==="
cat "$OUT_DIR/$LABEL.hwmon.log" | tail -n 25
exit $RC
