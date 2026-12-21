#!/bin/bash
# One GPU window for Strata PRs 10547 + 10548 + 10550 on top of v0.2.36.1.
# Watchdog must already be running. Frees the cards on the way out. Never reboots.
# New configs stop at 60 minutes so the 75 minute watchdog is not what ends the run,
# and production is back inside 80 minutes of the take.
set -u
BASE=$HOME/engines/strata-prs-10547-10550
echo $$ > "$BASE/run.pid"
OUT=$BASE/runs
PY=$HOME/engines/strata-venv/bin/python
M=$HOME/models/nemochonk-strata-0236
H=$BASE/harness
OLDH=$HOME/engines/strata-0236/harness
mkdir -p "$OUT"
rm -f "$BASE/WINDOW_DONE" "$BASE/STOP"
LOG=$BASE/downtime.log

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
  date +%s > "$BASE/WINDOW_DONE"
}
trap cleanup EXIT

if [[ ! -f "$BASE/watchdog.pid" ]] || ! kill -0 "$(cat "$BASE/watchdog.pid")" 2>/dev/null; then
  echo "REFUSING take: watchdog is not running" | tee -a "$LOG"
  exit 1
fi
if [[ ! -x "$BASE/engine/strata-nemochonk" ]]; then
  echo "REFUSING take: engine binary missing" | tee -a "$LOG"
  exit 1
fi
pre=$(curl -s -m 5 http://10.0.0.20:8040/health || true)
echo "$pre" | grep -q '"loaded": true' || { echo "REFUSING take: production not loaded: $pre" | tee -a "$LOG"; exit 1; }
echo "$(date -Is) PRE $pre" | tee -a "$LOG"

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

sudo -n dmesg -T 2>/dev/null | grep -E 'Xid|NVRM:' > "$OUT/xid-before.txt" || true

date +%s > "$BASE/TAKE_STAMP"
echo "$(date -Is) TAKE" | tee -a "$LOG"
"$HOME/bin/bench-gpu" take grok strata-prs || exit 1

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
$PY -c "import json;json.load(open('$OUT/planner.json'))['one']['Compact']['memory_args']" || { echo "PLANNER_FAIL $(date -Is)" | tee -a "$LOG"; exit 1; }
echo "PLANNER $(date -Is)" | tee -a "$LOG"
cat "$OUT/planner.json" | tee -a "$LOG"

ram_of() {
  $PY -c "import json;a=json.load(open('$OUT/planner.json'))['one']['$1']['memory_args'];print(a[a.index('--ram-gib')+1])"
}
free -m > "$OUT/free-after-take.txt"

START=$(date +%s)
# Stop starting new configs at 60 min. Watchdog frees at 75. Health must be back by 80.
budget_ok() { local now=$(date +%s); [[ $((now - START)) -lt $((60 * 60)) ]]; }

# Stock-env restores the v0.2.36 Pascal defaults on this combined binary.
# 10547: GDP fast was on, trunk DP4A was X16. 10550: trunk_dp and expert_i8 were off.
# 10548 stays off unless NCX_PEER_PP=1.
STOCK_ENV="NCX_GDP_FAST=1 NCX_PP_X16=1 NCX_TRUNK_DP=0 NCX_EXP_I8=0"
ONLY_10547="NCX_TRUNK_DP=0 NCX_EXP_I8=0"
ONLY_10548="NCX_GDP_FAST=1 NCX_PP_X16=1 NCX_TRUNK_DP=0 NCX_EXP_I8=0 NCX_PEER_PP=1"
ONLY_10550="NCX_GDP_FAST=1 NCX_PP_X16=1"
ALL_PEER="NCX_PEER_PP=1"

run() {
  local tag="$1" pack="$2" ctx="$3" extra="$4" stages="$5" ncx_env="$6"
  if [[ -f "$BASE/STOP" ]]; then echo "STOP set, skipping $tag"; return 0; fi
  if ! budget_ok; then echo "BUDGET skip $tag $(date -Is)" | tee -a "$LOG"; return 0; fi
  echo "=== $tag ctx=$ctx extra=$extra env=$ncx_env stages=$stages $(date -Is)" | tee -a "$LOG"
  $PY "$H/strata_bench.py" --tag "$tag" --pack "$pack" --out "$OUT" --ctx "$ctx" \
    --ref "$OLDH/ref_llama_20261217.json" --nauta-text "$OLDH/nauta_3000.txt" \
    --extra "$extra" --stages "$stages" --pause --nsamp 5 \
    --ncx-env "$ncx_env" --ready-timeout 240 --gen-timeout 420 \
    2>&1 | tee -a "$OUT/window.log" | grep -a -E "^READY|^empty|^depth|^parity|^fill16k|^fill32k|^probe|^SMI|^ERROR|^WROTE|^HOT|^STOPPED|^CONT|^TOKENIZER" || true
  rc=${PIPESTATUS[0]}
  if [[ ! -f "$OUT/${tag}.json" ]]; then
    echo "BENCH_ABORT $tag rc=$rc no json $(date -Is)" | tee -a "$LOG"
    # A missing json is a harness failure. Keep going only if STOP is set; otherwise abort the window.
    exit 1
  fi
  if [[ -f "$OUT/${tag}.engine.log" ]]; then
    grep -a -E "peer:|CPU expert|host link|speculative|dp4a|DP4A|grouped|bf16|pp-pool|pp_x16|trunk|GDP|expert_i8|Xid|error|super " "$OUT/${tag}.engine.log" | head -60 > "$OUT/${tag}.keylines.txt" || true
  fi
  if $PY -c "import json,sys; d=json.load(open('$OUT/${tag}.json')); sys.exit(0 if not d.get('error') else 1)"; then
    echo "OK $tag $(date -Is)" | tee -a "$LOG"
  else
    echo "RUN_ERROR $tag $(date -Is)" | tee -a "$LOG"
    # Keep the window. A hung or failed config is a result, not a reason to drop production longer than needed.
  fi
}

RC=$(ram_of Compact)
RU=$(ram_of Ultra)
echo "RAM compact=$RC ultra=$RU" | tee -a "$LOG"

FULL="nauta,depth,fill16k,fill32k"
CP="NemoChonk-Nano-95B-A7B-Compact.strata"
UP="NemoChonk-Nano-95B-A7B-Ultra.strata"
PEER="--ram-gib $RC --peer-device 1 --peer-pool"
PEERU="--ram-gib $RU --peer-device 1 --peer-pool"

# Short probe first. If direct peer-pool with NCX_PEER_PP=1 does not come up, the full runs still record the error.
run probe-all-peer "$CP" 131072 "$PEER" "probe" "$ALL_PEER"

# Headline: all three PRs, both cards, same flags as the 0.2.36 peer-pool row.
run compact-all-peer "$CP" 131072 "$PEER" "$FULL" "$ALL_PEER"
# Same binary with the PR defaults turned back off. Separates the source build from the PR diff.
run compact-ctrl-peer "$CP" 131072 "$PEER" "$FULL" "$STOCK_ENV"
# One card. 10548 does not apply. 10547 and 10550 do.
run compact-all "$CP" 131072 "--ram-gib $RC" "$FULL" ""
run compact-only-10547 "$CP" 131072 "$PEER" "$FULL" "$ONLY_10547"
run compact-only-10548 "$CP" 131072 "$PEER" "$FULL" "$ONLY_10548"
run compact-only-10550 "$CP" 131072 "$PEER" "$FULL" "$ONLY_10550"
run compact-all-cpu7 "$CP" 131072 "--ram-gib $RC --cpu-experts 7" "$FULL" ""
run ultra-all-peer "$UP" 131072 "$PEERU" "$FULL" "$ALL_PEER"
run ultra-all "$UP" 131072 "--ram-gib $RU" "$FULL" ""
run ultra-all-cpu7 "$UP" 131072 "--ram-gib $RU --cpu-experts 7" "nauta,depth,fill16k" ""

sudo -n dmesg -T 2>/dev/null | grep -E 'Xid|NVRM:' > "$OUT/xid-after.txt" || true
echo "$(date -Is) WINDOW_BODY_DONE" | tee -a "$LOG"
