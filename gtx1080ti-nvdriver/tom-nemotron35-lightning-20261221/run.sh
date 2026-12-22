#!/bin/bash
# Bench Beer-Gut-Boomer Nemotron 3.5 Lightning PF-Q4_1 on 2x GTX 1080 Ti.
# Card command is llama-cli -ngl 99 -sm row -ts 1,1.
# llama-bench splits -ts on commas into separate runs, so the same split is -ts 1/1 there.
# Model context_length is 1048576; llama-cli -c 0 would allocate that. Cap at 4096.
set -u
LOGDIR=/home/dino/work/tom-nemotron35-20261221
MODELDIR=/home/dino/models/tom-nemotron35-lightning
PART="$MODELDIR/nemotron-3.5-lightning-30b-a3b-PF-Q4_1.gguf.partial"
MODEL="$MODELDIR/nemotron-3.5-lightning-30b-a3b-PF-Q4_1.gguf"
BIN=/home/dino/llama.cpp-muse/build-cuda/bin
EXPECT=20918093312
mkdir -p "$LOGDIR"
exec >>"$LOGDIR/run.log" 2>&1
echo "===== RUN START $(date -Is) ====="

export LD_LIBRARY_PATH="$BIN:/home/dino/cuda-12.9/targets/x86_64-linux/lib:/home/dino/cuda-12.9/lib64:/home/dino/llama/libs"
export HF_HUB_OFFLINE=1

LP=(sudo -n python3 "$HOME/nvdriver/tools/rmapi_namespace_launcher.py"
  --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0
  --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1
  --bdf 0=0000:01:00.0
  --bdf 1=0000:02:00.0
  --user 1000:1000
  --)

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
    pkill -f "nemotron-3.5-lightning-30b-a3b-PF-Q4_1.gguf" 2>/dev/null || true
    sleep 3
    pkill -9 -f "nemotron-3.5-lightning-30b-a3b-PF-Q4_1.gguf" 2>/dev/null || true
    sleep 1
    if [[ "$TAKEN" == 1 ]]; then
        local owner
        owner=$(/usr/local/bin/gpu-owner-ctl status || true)
        echo "OWNER before free: $owner"
        if [[ "$owner" == *grok* ]]; then
            ~/bin/bench-gpu free --resume || echo "FREE_FAILED"
        else
            echo "SKIP free, owner is not grok"
            if systemctl is-active --quiet llama-qwen4.service; then
                echo "production unit already active"
            fi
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

if pgrep -x wget >/dev/null; then
    echo "WGET_STILL_RUNNING"
    exit 1
fi
if [[ ! -f "$MODEL" ]]; then
    sz=$(stat -c %s "$PART")
    echo "PARTIAL_BYTES $sz"
    if [[ "$sz" != "$EXPECT" ]]; then
        echo "SIZE_BAD expected $EXPECT"
        exit 1
    fi
    mv "$PART" "$MODEL"
fi
echo "MODEL_BYTES $(stat -c %s "$MODEL")"
cd "$MODELDIR"
if ! grep 'PF-Q4_1\.gguf$' SHA256SUMS.txt | sha256sum -c | tee "$LOGDIR/sha256.txt"; then
    echo "SHA_FAIL"
    exit 1
fi
cd "$LOGDIR"
cp -a "$MODELDIR/README.md" "$MODELDIR/SHA256SUMS.txt" "$MODELDIR/worker_manifest.json" \
    "$MODELDIR/nemotron-3.5-lightning-30b-a3b-PF-Q4_1.gguf.audit.json" "$LOGDIR/" || true

echo "TAKE_BEGIN $(date -Is)"
if ! ~/bin/bench-gpu take grok tom-nemotron; then
    echo "TAKE_FAILED"
    exit 1
fi
TAKEN=1
echo "TAKE_OK $(/usr/local/bin/gpu-owner-ctl status)"

# 60 min backstop. Fires only if this job still holds the GPUs.
(
    sleep 3600
    owner=$(/usr/local/bin/gpu-owner-ctl status || true)
    echo "WATCHDOG $(date -Is) owner=$owner"
    if [[ "$owner" == *grok* && "$owner" == *tom-nemotron* ]]; then
        pkill -9 -f "nemotron-3.5-lightning-30b-a3b-PF-Q4_1.gguf" || true
        sleep 3
        ~/bin/bench-gpu free --resume || true
        sleep 5
        systemctl --user start qwen4-play || true
        echo "WATCHDOG_FREED"
    fi
) >>"$LOGDIR/watchdog.log" 2>&1 &
echo $! >"$LOGDIR/watchdog.pid"

sudo -n dmesg | wc -l >"$LOGDIR/dmesg.start"

(
    while true; do
        ts=$(date -Is)
        "${LP[@]}" nvidia-smi --query-gpu=index,temperature.gpu,utilization.gpu,memory.used,memory.total,clocks.gr,clocks.mem,power.draw --format=csv,noheader 2>/dev/null \
            | grep -E '^[0-9],' | sed "s/^/$ts /"
        sleep 15
    done
) >>"$LOGDIR/smi.csv" 2>&1 &
echo $! >"$LOGDIR/smi.pid"
# The sampler is a background loop. Kill its whole group on restore.
# (pid is the subshell; children are nvidia-smi via the launcher.)

echo "IDLE_VRAM $(date -Is)"
"${LP[@]}" nvidia-smi --query-gpu=index,memory.used,memory.total,temperature.gpu --format=csv,noheader 2>/dev/null \
    | grep -E '^[0-9],' | tee "$LOGDIR/idle-vram.txt" || true

bench_complete() {
    python3 - "$1" << 'PY'
import json, sys
path = sys.argv[1]
pp = tg = False
try:
    lines = open(path)
except FileNotFoundError:
    sys.exit(1)
for line in lines:
    line = line.strip()
    if not line:
        continue
    try:
        r = json.loads(line)
    except json.JSONDecodeError:
        continue
    ts = r.get("samples_ts") or []
    if len(ts) < 3:
        continue
    if int(r.get("n_prompt") or 0) >= 4096 and int(r.get("n_gen") or 0) == 0:
        pp = True
    if int(r.get("n_gen") or 0) >= 256 and int(r.get("n_prompt") or 0) == 0:
        tg = True
sys.exit(0 if pp and tg else 1)
PY
}

run_bench() {
    local tag="$1" sm="$2" ts="$3" secs="$4"
    pkill -f "nemotron-3.5-lightning-30b-a3b-PF-Q4_1.gguf" 2>/dev/null || true
    sleep 2
    echo "BENCH_BEGIN $tag sm=$sm ts=$ts secs=$secs $(date -Is)"
    timeout -k 30 "$secs" "${LP[@]}" env LD_LIBRARY_PATH="$LD_LIBRARY_PATH" HF_HUB_OFFLINE=1 \
        "$BIN/llama-bench" \
        -m "$MODEL" \
        -ngl 99 -sm "$sm" -ts "$ts" \
        -p 4096 -n 256 -r 3 \
        --progress \
        -o jsonl \
        >"$LOGDIR/bench-$tag.jsonl" 2>"$LOGDIR/bench-$tag.err"
    local rc=$?
    echo "BENCH_END $tag rc=$rc $(date -Is)"
    if bench_complete "$LOGDIR/bench-$tag.jsonl"; then
        echo "BENCH_${tag}_OK"
        return 0
    fi
    echo "BENCH_${tag}_INCOMPLETE"
    echo "BENCH_ERR_TAIL $tag"
    tail -n 50 "$LOGDIR/bench-$tag.err" || true
    return 1
}

BENCH_TAG=""
SM_Q=row
TS_Q="1,1"
if run_bench row row "1/1" 1500; then
    BENCH_TAG=row
elif grep -Eqi 'out of memory|cudaMalloc' "$LOGDIR/bench-row.err"; then
    echo "BENCH_ROW_OOM skip layer fallback"
else
    echo "BENCH_FALLBACK_LAYER"
    if run_bench layer layer "1/1" 900; then
        BENCH_TAG=layer
        SM_Q=layer
    fi
fi

if [[ -n "$BENCH_TAG" ]]; then
    python3 - "$LOGDIR/bench-$BENCH_TAG.jsonl" << 'PY' | tee "$LOGDIR/numbers.txt"
import json, sys
rows = []
for line in open(sys.argv[1]):
    line = line.strip()
    if not line:
        continue
    rows.append(json.loads(line))
def med(xs):
    ys = sorted(float(x) for x in xs)
    n = len(ys)
    if n == 0:
        return None
    if n % 2:
        return ys[n // 2]
    return 0.5 * (ys[n // 2 - 1] + ys[n // 2])
for r in rows:
    ts = r.get("samples_ts") or []
    label = []
    for k in ("n_prompt", "n_gen", "n_depth", "split_mode", "tensor_split", "n_gpu_layers", "flash_attn"):
        if k in r:
            label.append(f"{k}={r[k]}")
    print(f"test {' '.join(label)}")
    print(f"  samples_ts={ts}")
    print(f"  median={med(ts)} avg={r.get('avg_ts')} stdev={r.get('stddev_ts')}")
PY
fi

run_q() {
    local name="$1"
    local prompt
    prompt=$(cat "$LOGDIR/prompt-$name.txt")
    echo "QUALITY_BEGIN $name $(date -Is)"
    timeout -k 20 900 "${LP[@]}" env LD_LIBRARY_PATH="$LD_LIBRARY_PATH" HF_HUB_OFFLINE=1 \
        "$BIN/llama-cli" \
        -m "$MODEL" \
        -ngl 99 -sm "$SM_Q" -ts "$TS_Q" \
        -c 4096 -n 768 --temp 0.6 \
        --single-turn --simple-io --no-display-prompt \
        -p "$prompt" \
        </dev/null >"$LOGDIR/quality-$name.txt" 2>"$LOGDIR/quality-$name.err" || echo "QFAIL $name $?"
    echo "QUALITY_END $name $(date -Is)"
}

if [[ -n "$BENCH_TAG" ]]; then
    printf '%s\n' 'A bat and a ball cost $1.10 total. The bat costs $1.00 more than the ball. How much does the ball cost? Reason briefly, then give the answer.' >"$LOGDIR/prompt-reason.txt"
    printf '%s\n' 'Write a Python function named fib that returns the nth Fibonacci number using a loop. Keep it under 15 lines.' >"$LOGDIR/prompt-code.txt"
    printf '%s\n' 'What is the capital city of Australia? Answer in one sentence.' >"$LOGDIR/prompt-fact.txt"
    run_q reason
    run_q code
    run_q fact
else
    echo "QUALITY_SKIPPED no successful bench load"
fi

echo "DONE_RUN $(date -Is) tag=${BENCH_TAG:-none}"
exit 0
