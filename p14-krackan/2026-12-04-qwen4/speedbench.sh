#!/usr/bin/env bash
# Qwen4 vs Qwen3.6 speed pass, cha0tikp14, 2026-12-04. Adapted from 2026-10-20/speedbench.sh.
# cells.txt lines: label|binary|model|extra flags.  Own server on :8095, tracked by PID (never pkill by name).
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
CELLS=${CELLS:-$HERE/cells.txt}; OUT=${OUT:-$HERE/raw/speed.jsonl}
IDLE=${IDLE:-60}; RUNS_CLEAN=${RUNS_CLEAN:-5}; RUNS_LOADED=${RUNS_LOADED:-3}; RUNS_DEEP=${RUNS_DEEP:-3}
PORT=8095; D=/sys/class/drm/card1/device; HW=$(ls -d $D/hwmon/hwmon* | head -1); SPID=""
python3 "$HERE/mkprompts.py" "$HERE"
telemetry() {
  local sclk pw tc vr gt av
  sclk=$(awk '/\*/{print $2}' $D/pp_dpm_sclk | head -1); pw=$(cat $HW/power1_average 2>/dev/null || echo 0)
  tc=$(( $(cat $HW/temp1_input 2>/dev/null || echo 0) / 1000 ))
  vr=$(( $(cat $D/mem_info_vram_used) / 1048576 )); gt=$(( $(cat $D/mem_info_gtt_used) / 1048576 ))
  av=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
  echo "\"sclk\":\"$sclk\",\"power_w\":$(python3 -c "print(round($pw/1e6,1))"),\"temp_c\":$tc,\"vram_mib\":$vr,\"gtt_mib\":$gt,\"avail_mib\":$av"
}
stop_server() { [ -n "$SPID" ] && kill "$SPID" 2>/dev/null; for i in $(seq 1 40); do [ -n "$SPID" ] && kill -0 "$SPID" 2>/dev/null || { SPID=""; return 0; }; sleep 1; done; kill -9 "$SPID"; SPID=""; sleep 2; }
trap stop_server EXIT
measure() {
  local label=$1 rep=$2 phase=$3 file=$4 runs=$5
  for r in $(seq 1 "$runs"); do
    local av; av=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
    if [ "$av" -lt 6000 ]; then echo "{\"cell\":\"$label\",\"error\":\"ABORT avail ${av}MiB < 6000\"}" >> "$OUT"; stop_server; exit 3; fi
    local tel; tel=$(telemetry)
    curl -s -m 1800 http://127.0.0.1:$PORT/completion -d @"$file" > /tmp/sb-resp.json
    python3 - "$label" "$rep" "$phase" "$r" "$tel" >> "$OUT" <<'PY'
import json,sys
label,rep,phase,r,tel=sys.argv[1:6]
try:
    t=json.load(open('/tmp/sb-resp.json'))['timings']
    d={'cell':label,'rep':int(rep),'phase':phase,'run':int(r),'pp_tps':round(t['prompt_per_second'],2),'tg_tps':round(t['predicted_per_second'],2),
       'n_prompt':t['prompt_n'],'n_pred':t['predicted_n'],'draft_n':t.get('draft_n'),'draft_accepted':t.get('draft_n_accepted')}
    d['valid']= d['n_pred']==128
except Exception as e:
    d={'cell':label,'rep':int(rep),'phase':phase,'run':int(r),'error':str(e)[:200],'valid':False}
d.update(json.loads('{'+tel+'}'))
print(json.dumps(d))
PY
  done
}
cell() {
  local rep=$1 label=$2 bin=$3 model=$4; shift 4
  stop_server; sync; sleep "$IDLE"
  LD_LIBRARY_PATH=$(dirname "$bin") nohup "$bin" --host 127.0.0.1 --port $PORT -m "$model" -ngl 99 -c 65536 -t 8 -fa on --jinja --no-warmup "$@" > "$HERE/raw/server-$label-rep$rep.log" 2>&1 &
  SPID=$!
  local up=0
  for i in $(seq 1 200); do curl -sf -m 3 http://127.0.0.1:$PORT/health >/dev/null 2>&1 && { up=1; break; }; kill -0 $SPID 2>/dev/null || break; sleep 3; done
  echo "{\"cell\":\"$label\",\"rep\":$rep,\"boot\":$up,\"mem\":{$(telemetry)}}" >> "$OUT"
  if [ $up = 0 ]; then stop_server; return 1; fi
  for w in 1 2; do curl -s -m 600 http://127.0.0.1:$PORT/completion -d @/tmp/sb-clean.json >/dev/null; done
  measure "$label" "$rep" clean /tmp/sb-clean.json "$RUNS_CLEAN"
  measure "$label" "$rep" loaded /tmp/sb-loaded.json "$RUNS_LOADED"
  measure "$label" "$rep" deep /tmp/sb-deep.json "$RUNS_DEEP"
  echo "{\"cell\":\"$label\",\"rep\":$rep,\"after\":{$(telemetry)}}" >> "$OUT"
  stop_server
}
echo "# $(date -Is) -ngl 99 -c 65536 -t 8 -fa on, kernel $(uname -r), governor $(powerprofilesctl get), AC $(cat /sys/class/power_supply/AC*/online), idle ${IDLE}s" >> "$OUT"
REP=${REP:-1}; ORDER=${ORDER:-fwd}
mapfile -t LINES < <(grep -v '^\s*#' "$CELLS" | grep -v '^\s*$')
if [ $ORDER = fwd ]; then idx=$(seq 0 $((${#LINES[@]}-1))); else idx=$(seq $((${#LINES[@]}-1)) -1 0); fi
for i in $idx; do
  IFS='|' read -r label bin model flags <<< "${LINES[$i]}"
  cell "$REP" "$label" "$bin" "$model" $flags
done
echo "SPEED-DONE $(date -Is)" >> "$OUT"
