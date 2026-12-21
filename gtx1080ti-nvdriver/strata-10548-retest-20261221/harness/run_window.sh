#!/bin/bash
# Serve-mode retest of Strata PR 10548 commit a54f2a6f9 on 2x GTX 1080 Ti.
# Same Compact pack, prompts, and --peer-pool flags as the 2026-12-21 morning receipt.
# Watchdog must already be running. Frees the cards on the way out. Never reboots.
# Restarts qwen4-play after production is back.
set -u
BASE=$HOME/engines/strata-10548-retest
echo $$ > "$BASE/run.pid"
OUT=$BASE/runs
PY=$HOME/engines/strata-venv/bin/python
M=$HOME/models/nemochonk-strata-0236
H=$BASE/harness
OLDH=$HOME/engines/strata-0236/harness
PRIOR=$HOME/engines/strata-prs-10547-10550/engine
NEW=$BASE/engine
mkdir -p "$OUT"
rm -f "$BASE/WINDOW_DONE" "$BASE/STOP"
LOG=$BASE/downtime.log

restore_play() {
  echo "$(date -Is) PLAY_START" | tee -a "$LOG"
  systemctl --user start qwen4-play >> "$LOG" 2>&1 || true
  local ok=""
  for _ in $(seq 1 20); do
    local h
    h=$(curl -s -m 3 http://10.0.0.20:8041/health || true)
    if echo "$h" | grep -q '"status":"ok"\|"status": "ok"'; then ok="$h"; break; fi
    sleep 3
  done
  echo "$(date -Is) PLAY ${ok:-MISSING}" | tee -a "$LOG"
}

cleanup() {
  echo "$(date -Is) CLEANUP" | tee -a "$LOG"
  for p in $(ps -eo pid,stat,comm | awk '$3 ~ /^llama-perplex|^llama-imatrix/ && $2 ~ /^T/ {print $1}'); do
    kill -CONT "$p" 2>/dev/null || true
    echo "CONT $p" | tee -a "$LOG"
  done
  for p in $(ps -eo pid,comm | awk '$2 ~ /^strata-nemochon/ || $2 == "ncx" {print $1}'); do
    sudo -n kill -TERM "$p" 2>/dev/null || true
  done
  owner=$(/usr/local/bin/gpu-owner-ctl status 2>/dev/null || true)
  echo "owner-before-free $owner" | tee -a "$LOG"
  case "$owner" in
    grok*) "$HOME/bin/bench-gpu" free --resume >> "$LOG" 2>&1 || true ;;
  esac
  ok=""
  for _ in $(seq 1 40); do
    h=$(curl -s -m 3 http://10.0.0.20:8040/health || true)
    if echo "$h" | grep -q '"loaded": true'; then ok="$h"; break; fi
    sleep 3
  done
  if [[ -z "$ok" ]]; then
    echo "$(date -Is) HEALTH missing, retry bench-serve" | tee -a "$LOG"
    "$HOME/bin/bench-serve" on >> "$LOG" 2>&1 || true
    sleep 15
    ok=$(curl -s -m 5 http://10.0.0.20:8040/health || true)
  fi
  echo "$(date -Is) HEALTH ${ok:-MISSING}" | tee -a "$LOG"
  restore_play
  date +%s > "$BASE/WINDOW_DONE"
}
trap cleanup EXIT

if [[ ! -f "$BASE/watchdog.pid" ]] || ! kill -0 "$(cat "$BASE/watchdog.pid")" 2>/dev/null; then
  echo "REFUSING take: watchdog is not running" | tee -a "$LOG"
  exit 1
fi
if [[ ! -x "$NEW/strata-nemochonk" ]]; then
  echo "REFUSING take: new engine binary missing" | tee -a "$LOG"
  exit 1
fi
if [[ ! -x "$PRIOR/strata-nemochonk" ]]; then
  echo "REFUSING take: prior engine binary missing" | tee -a "$LOG"
  exit 1
fi
pre=$(curl -s -m 5 http://10.0.0.20:8040/health || true)
echo "$pre" | grep -q '"loaded": true' || { echo "REFUSING take: production not loaded: $pre" | tee -a "$LOG"; exit 1; }
echo "$(date -Is) PRE $pre" | tee -a "$LOG"
playpre=$(curl -s -m 5 http://10.0.0.20:8041/health || true)
echo "$(date -Is) PLAY_PRE $playpre" | tee -a "$LOG"

echo "PREFLIGHT $(date -Is)" | tee -a "$LOG"
set -o pipefail
$PY - << 'PY' | tee -a "$LOG"
import sys
sys.path[:0] = ["/home/dino/engines/strata-0236/src/terminal", "/home/dino/engines/strata-0236/src/terminal/tools"]
import nemochonk_tokenizer as T
tok = T.load_hf("/home/dino/models/nemochonk-strata-0236/tokenizer/tokenizer.json")
ids = tok.encode("The capital of France is", parse_special=False)
assert ids
print("TOKENIZER_OK", len(ids))
PY
pf=$?
set +o pipefail
[[ $pf -eq 0 ]] || { echo "REFUSING: tokenizer preflight failed" | tee -a "$LOG"; exit 1; }

sha256sum "$NEW/strata-nemochonk" "$PRIOR/strata-nemochonk" /home/dino/engines/strata/build-q4lite/strata > "$OUT/sha256-before.txt"
cp -a "$OUT/sha256-before.txt" "$OUT/sha256-prod-before.txt"
sudo -n dmesg -T 2>/dev/null | grep -E 'Xid|NVRM:' > "$OUT/xid-before.txt" || true

date +%s > "$BASE/TAKE_STAMP"
echo "$(date -Is) TAKE" | tee -a "$LOG"
"$HOME/bin/bench-gpu" take grok strata10548 || exit 1

$PY - << 'PY' > "$OUT/planner.json"
import json, sys
sys.path[:0] = ["/home/dino/engines/strata-0236/src/terminal", "/home/dino/engines/strata-0236/src/terminal/tools"]
from strata_control import nemochonk_fit as N, split_engine
total, avail = split_engine.ram_gib()
one = [{"index": 0, "vram_gb": 11.0, "compute_cap": "6.1"}]
two = one + [{"index": 1, "vram_gb": 11.0, "compute_cap": "6.1"}]
out = {"total_gib": round(total, 2), "avail_gib": round(avail, 2)}
for n, gpus in (("one", one), ("two", two)):
    out[n] = {}
    for build in ("Compact", "Ultra"):
        p = N.launch_plan(build, gpus, total, ram_available_gib=avail, vision=False, ctx=131072)
        out[n][build] = {k: p.get(k) for k in ("ctx", "mode", "tier", "fits", "note", "warnings", "args", "memory_args", "resident_pct", "experts_vram_gib", "experts_ram_gib", "ram_budget_gib", "ssd_gib", "elastic", "kv")}
print(json.dumps(out, indent=2, default=str))
PY
echo "PLANNER $(date -Is)" | tee -a "$LOG"
# Like-for-like with the morning receipt: Compact --ram-gib 30.48, even if the planner shifts.
RAM=30.48
echo "RAM fixed $RAM planner_says $($PY -c "import json;a=json.load(open('$OUT/planner.json'))['one']['Compact']['memory_args'];print(a[a.index('--ram-gib')+1] if '--ram-gib' in a else 'NONE')" 2>/dev/null || echo FAIL)" | tee -a "$LOG"
free -m > "$OUT/free-after-take.txt"

START=$(date +%s)
# Stop starting new configs at 48 min. Watchdog frees at 60.
budget_ok() { local now=$(date +%s); [[ $((now - START)) -lt $((48 * 60)) ]]; }

# Same env as the morning "#10548 alone" row.
ENV_PEER="NCX_GDP_FAST=1 NCX_PP_X16=1 NCX_TRUNK_DP=0 NCX_EXP_I8=0 NCX_PEER_PP=1"

run() {
  local tag="$1" bin="$2" libdir="$3"
  if [[ -f "$BASE/STOP" ]]; then echo "STOP set, skipping $tag"; return 0; fi
  if ! budget_ok; then echo "BUDGET skip $tag $(date -Is)" | tee -a "$LOG"; return 0; fi
  echo "=== $tag bin=$bin $(date -Is)" | tee -a "$LOG"
  $PY "$H/strata_bench.py" --tag "$tag" --pack "NemoChonk-Nano-95B-A7B-Compact.strata" --out "$OUT" --ctx 131072 \
    --ref "$OLDH/ref_llama_20261217.json" --nauta-text "$OLDH/nauta_3000.txt" \
    --extra "--ram-gib $RAM --peer-device 1 --peer-pool" --stages "nauta,depth,fill16k,fill32k" --pause --nsamp 5 \
    --ncx-env "$ENV_PEER" --ready-timeout 240 --gen-timeout 420 \
    --bin "$bin" --libdir "$libdir" \
    2>&1 | tee -a "$OUT/window.log" | grep -a -E "^READY|^empty|^depth|^fill16k|^fill32k|^probe|^SMI|^ERROR|^WROTE|^HOT|^STOPPED|^CONT|^TOKENIZER" || true
  rc=${PIPESTATUS[0]}
  if [[ ! -f "$OUT/${tag}.json" ]]; then
    echo "BENCH_ABORT $tag rc=$rc no json $(date -Is)" | tee -a "$LOG"
    exit 1
  fi
  if [[ -f "$OUT/${tag}.engine.log" ]]; then
    grep -a -E "peer:|CPU expert|host link|speculative|dp4a|DP4A|grouped|bf16|pp-pool|pp_x16|trunk|GDP|expert_i8|Xid|error|super |PCIe" "$OUT/${tag}.engine.log" > "$OUT/${tag}.keylines.txt" || true
  fi
  if $PY -c "import json,sys; d=json.load(open('$OUT/${tag}.json')); sys.exit(0 if not d.get('error') else 1)"; then
    echo "OK $tag $(date -Is)" | tee -a "$LOG"
  else
    echo "RUN_ERROR $tag $(date -Is)" | tee -a "$LOG"
  fi
  sleep 15
}

# ABBA. A is the morning binary (combined tree, 10548-alone env). B is a54f2a6f9.
run abba-A1-prior "$PRIOR/strata-nemochonk" "$PRIOR"
run abba-B1-fix "$NEW/strata-nemochonk" "$NEW"
run abba-B2-fix "$NEW/strata-nemochonk" "$NEW"
run abba-A2-prior "$PRIOR/strata-nemochonk" "$PRIOR"

sudo -n dmesg -T 2>/dev/null | grep -E 'Xid|NVRM:' > "$OUT/xid-after.txt" || true
sha256sum /home/dino/engines/strata/build-q4lite/strata > "$OUT/sha256-prod-after.txt"
echo "$(date -Is) WINDOW_BODY_DONE" | tee -a "$LOG"
