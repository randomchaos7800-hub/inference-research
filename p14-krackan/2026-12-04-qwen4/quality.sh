#!/usr/bin/env bash
# quality pass: lines in quality.txt = label|binary|model|flags ; seeds 1 2 interleaved. Own server :8095 by PID.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); cd "$HERE"; P=raw/progress.log
log() { echo "$(date -Is) $*" >> $P; }
SPID=""
stop_server() { [ -n "$SPID" ] && kill "$SPID" 2>/dev/null; for i in $(seq 1 40); do [ -n "$SPID" ] && kill -0 "$SPID" 2>/dev/null || { SPID=""; return 0; }; sleep 1; done; kill -9 "$SPID"; SPID=""; }
trap stop_server EXIT
mapfile -t Q < <(grep -v '^\s*#' quality.txt | grep -v '^\s*$')
for seed in 1 2; do
  for line in "${Q[@]}"; do
    IFS='|' read -r label bin model flags <<< "$line"
    stop_server; sleep 20
    LD_LIBRARY_PATH=$(dirname "$bin") nohup "$bin" --host 127.0.0.1 --port 8095 -m "$model" -ngl 99 -c 131072 -t 8 -fa on --jinja --no-warmup $flags > "raw/qserver-$label-s$seed.log" 2>&1 &
    SPID=$!
    up=0; for i in $(seq 1 200); do curl -sf -m 3 http://127.0.0.1:8095/health >/dev/null 2>&1 && { up=1; break; }; kill -0 $SPID 2>/dev/null || break; sleep 3; done
    if [ $up = 0 ]; then log "quality $label seed $seed NO BOOT"; continue; fi
    python3 harness.py --base http://127.0.0.1:8095 --label "$label" --seed "$seed" --out raw/quality.jsonl >> raw/quality-console.log 2>&1
    log "quality $label seed $seed done; avail=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)MiB"
  done
done
stop_server; log "QUALITY-DONE"
