#!/bin/bash
set -euo pipefail
LABEL=$1
SPEC=$2
STRESS_S=${3:-120}
RUN_LLAMA=${4:-0}
OUT=~/nvdriver-logs/run12
HW=/sys/class/hwmon/hwmon1

echo "=== STEP $LABEL: spec=\"$SPEC\" stress=${STRESS_S}s ==="
# Ensure idle before changing tune
for _ in $(seq 1 15); do
  m=$(cat "$HW/mem_clock_mhz")
  [ "$m" -le 450 ] && break
  sleep 1
done
echo "pre_idle: gpc=$(cat $HW/gpc_clock_mhz)MHz mem=$(cat $HW/mem_clock_mhz)MHz temp=$(cat $HW/temp1_input)mC"

echo 3 | sudo -n tee /sys/module/nvidia_rs/parameters/gp10x_mclk_p0 >/dev/null
printf "%s" "$SPEC" | sudo -n tee /sys/module/nvidia_rs/parameters/gp10x_mclk_tune >/dev/null
sleep 1
sudo -n dmesg -c >/dev/null || true

# 1. Sanity bw_test + training/clock check
set +e
~/nvdriver-logs/run12/run_cuda.sh ~/nvdriver-logs/run3/bw_test.py > "$OUT/$LABEL.bw_cold.txt" 2>&1
BW_RC=$?
set -e
sudo -n dmesg > "$OUT/$LABEL.bw_cold.dmesg"
MCLK_HEX=$(grep "4c4701d1" "$OUT/$LABEL.bw_cold.dmesg" | head -n1 | awk "{print \$NF}")
MCLK_KHZ=$((16#${MCLK_HEX:-0}))
TRAIN_HEX=$(grep "4c4701ea" "$OUT/$LABEL.bw_cold.dmesg" | head -n1 | awk "{print \$NF}")
ERR_LINES=$(grep -cE "4c4701df|4c470200" "$OUT/$LABEL.bw_cold.dmesg" || true)
BW_COLD=$(grep "DtoD " "$OUT/$LABEL.bw_cold.txt" | tail -n1 || echo "NONE")
echo "sanity: rc=$BW_RC mclk_cnt=${MCLK_KHZ}kHz train=0x${TRAIN_HEX:-NA} err_notes=$ERR_LINES | $BW_COLD"
if [ "$BW_RC" -ne 0 ] || [ "${TRAIN_HEX:-bad}" != "00000000" ] || [ "$ERR_LINES" -ne 0 ]; then
  echo "FAIL_SANITY: reverting gp10x_mclk_tune=0"
  printf "0" | sudo -n tee /sys/module/nvidia_rs/parameters/gp10x_mclk_tune >/dev/null
  grep -E "4c4701d|4c4701e|4c47020" "$OUT/$LABEL.bw_cold.dmesg" | tail -n 25
  exit 10
fi

# 2. Warm VRAM stress
if [ "$STRESS_S" -gt 0 ]; then
  set +e
  ~/nvdriver-logs/run12/run_cuda.sh ~/nvdriver-logs/run10-neon/vram_stress.py "$STRESS_S" 10752 400000 > "$OUT/$LABEL.stress.log" 2>&1
  STRESS_RC=$?
  set -e
  sudo -n dmesg > "$OUT/$LABEL.stress.dmesg"
  S_ERR_NOTES=$(grep -cE "4c4701df|4c470200" "$OUT/$LABEL.stress.dmesg" || true)
  echo "stress: rc=$STRESS_RC err_notes=$S_ERR_NOTES"
  grep -E "SUMMARY|passes=|grand_word|SAFETY|FATAL|MISMATCH" "$OUT/$LABEL.stress.log" | tail -n 10
  if [ "$STRESS_RC" -ne 0 ] || [ "$S_ERR_NOTES" -ne 0 ]; then
    echo "FAIL_STRESS: reverting gp10x_mclk_tune=0"
    printf "0" | sudo -n tee /sys/module/nvidia_rs/parameters/gp10x_mclk_tune >/dev/null
    exit 11
  fi
fi

# 3. Warm bw_test (3 trials)
for k in 1 2 3; do
  ~/nvdriver-logs/run12/run_cuda.sh ~/nvdriver-logs/run3/bw_test.py > "$OUT/$LABEL.bw_warm_$k.txt" 2>&1
  grep "DtoD " "$OUT/$LABEL.bw_warm_$k.txt"
done
echo "post_bw_temp=$(cat $HW/temp1_input)mC"

# 4. Optional 7B llama-bench (3 runs or 1x -r 3)
if [ "$RUN_LLAMA" -ge 1 ]; then
  for i in $(seq 1 "$RUN_LLAMA"); do
    ~/nvdriver-logs/run12/run_llama.sh "$LABEL-7b-$i" ~/llama/models/Qwen2.5-7B-Instruct-Q4_K_M.gguf
  done
fi

# 5. Verify clean idle restore
sleep 6
echo "post_idle: gpc=$(cat $HW/gpc_clock_mhz)MHz mem=$(cat $HW/mem_clock_mhz)MHz temp=$(cat $HW/temp1_input)mC"
