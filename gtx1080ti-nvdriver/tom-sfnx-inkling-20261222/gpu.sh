#!/bin/bash
# Two-card window. Q4_1 is 14.99 GiB, so it does not fit one 11 GB card.
set -u
LOGDIR=/home/dino/work/tom-sfnx-inkling-20261222/run
M=/home/dino/models/tom-inkling-20261222
Q=$M/Inkling-2-Mini-Pascal-GP104-Q4_1.gguf
D=$M/dspark-Inkling-2-Mini-Z420-Q8_0.gguf
EXPECT_Q=16099116736
EXPECT_D=404175712
mkdir -p "$LOGDIR"
exec >>"$LOGDIR/run.log" 2>&1
echo "===== GPU SCRIPT $(date -Is) ====="

if [[ ! -x /home/dino/work/tom-sfnx-inkling-20261222/src/bin/ink_run ]]; then
  echo "NO_BINARY"; exit 1
fi
if [[ "$(stat -c %s "$Q")" != "$EXPECT_Q" || "$(stat -c %s "$D")" != "$EXPECT_D" ]]; then
  echo "SIZE_BAD q=$(stat -c %s "$Q" 2>/dev/null) d=$(stat -c %s "$D" 2>/dev/null)"
  exit 1
fi
if [[ ! -f "$LOGDIR/prompts/reason.ids" ]]; then
  echo "NO_PROMPTS"; exit 1
fi

export LD_LIBRARY_PATH="/home/dino/llama.cpp-muse/build-cuda/bin:/home/dino/cuda-12.9/targets/x86_64-linux/lib:/home/dino/cuda-12.9/lib64:/home/dino/llama/libs"

TAKEN=0
restore() {
  local rc=$?
  trap - EXIT
  echo "RESTORE begin rc=$rc $(date -Is)"
  if [[ -f "$LOGDIR/watchdog.pid" ]]; then
    kill "$(cat "$LOGDIR/watchdog.pid")" 2>/dev/null || true
  fi
  if [[ -f "$LOGDIR/smi.pid" ]]; then
    kill "$(cat "$LOGDIR/smi.pid")" 2>/dev/null || true
    pkill -P "$(cat "$LOGDIR/smi.pid")" 2>/dev/null || true
  fi
  pkill -f "tom-inkling-20261222/Inkling-2-Mini-Pascal-GP104-Q4_1.gguf" 2>/dev/null || true
  pkill -f "bin/ink_run" 2>/dev/null || true
  sleep 3
  pkill -9 -f "bin/ink_run" 2>/dev/null || true
  sleep 1
  if [[ "$TAKEN" == 1 ]]; then
    local owner
    owner=$(/usr/local/bin/gpu-owner-ctl status || true)
    echo "OWNER before free: $owner"
    if [[ "$owner" == *grok* ]]; then
      ~/bin/bench-gpu free --resume || echo "FREE_FAILED"
    else
      echo "SKIP free, owner is not grok: $owner"
    fi
    local i
    for i in $(seq 1 60); do
      owner=$(/usr/local/bin/gpu-owner-ctl status || true)
      [[ "$owner" == "serving qwen4"* ]] && break
      sleep 2
    done
    echo "OWNER after resume: $owner"
    if [[ "$owner" == "serving qwen4"* ]]; then
      systemctl --user start qwen4-play || echo "PLAY_START_FAILED"
    else
      echo "PLAY_NOT_STARTED owner=$owner"
    fi
    local h0 h1
    for i in $(seq 1 90); do
      h1=$(curl -sf -m 3 http://10.0.0.20:8041/health || true)
      [[ "$h1" == *ok* ]] && break
      sleep 2
    done
    h0=$(curl -sf -m 5 http://10.0.0.20:8040/health || echo FAIL)
    h1=$(curl -sf -m 5 http://10.0.0.20:8041/health || echo FAIL)
    echo "HEALTH 8040: $h0"
    echo "HEALTH 8041: $h1"
    echo "PLAY_UNIT: $(systemctl --user is-active qwen4-play || true)"
    echo "PROD_UNIT: $(systemctl is-active llama-qwen4.service || true)"
  fi
  if [[ -f "$LOGDIR/dmesg.start" ]]; then
    sudo -n dmesg | tail -n +"$(( $(cat "$LOGDIR/dmesg.start") + 1 ))" \
      | grep -Ei 'xid|mmu|oops|bug:|fault' | grep -v planned \
      | tee "$LOGDIR/dmesg-hits.txt" || true
  fi
  echo "RESTORE end $(date -Is)"
  exit "$rc"
}
trap restore EXIT

echo "TAKE_BEGIN $(date -Is)"
if ! ~/bin/bench-gpu take grok tom-sfnx; then
  echo "TAKE_FAILED"
  exit 1
fi
TAKEN=1
echo "TAKE_OK $(/usr/local/bin/gpu-owner-ctl status)"

(
  sleep 3600
  owner=$(/usr/local/bin/gpu-owner-ctl status || true)
  echo "WATCHDOG $(date -Is) owner=$owner"
  if [[ "$owner" == *grok* && "$owner" == *tom-sfnx* ]]; then
    pkill -9 -f "bin/ink_run" || true
    pkill -9 -f "llama-bench" || true
    sleep 3
    ~/bin/bench-gpu free --resume || true
    sleep 5
    systemctl --user start qwen4-play || true
    echo "WATCHDOG_FREED"
  fi
) >>"$LOGDIR/watchdog.log" 2>&1 &
echo $! >"$LOGDIR/watchdog.pid"

sudo -n dmesg | wc -l >"$LOGDIR/dmesg.start"

echo "LAUNCH $(date -Is)"
sudo -n env LD_LIBRARY_PATH="$LD_LIBRARY_PATH" \
  python3 "$HOME/nvdriver/tools/rmapi_namespace_launcher.py" \
  --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 \
  --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 \
  --bdf 0=0000:01:00.0 \
  --bdf 1=0000:02:00.0 \
  --user 1000:1000 \
  -- bash /home/dino/work/tom-sfnx-inkling-20261222/inner.sh
echo "LAUNCH_RC $? $(date -Is)"
