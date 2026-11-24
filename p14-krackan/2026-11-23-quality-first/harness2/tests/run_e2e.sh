#!/usr/bin/env bash
# End-to-end test of harness2 against the mock server (no real model). Usage: tests/run_e2e.sh
set -euo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd); cd "$HERE"
W=${W:-$(mktemp -d "${TMPDIR:-/tmp}/harness2-e2e.XXXXXX")}; mkdir -p "$W"
export SIMTERM_CONFIG="$W/simterm.yaml" SIMTERM_CACHE_DIR="$W/simcache"
printf 'argv: ["/bin/false"]\ntimeout_s: 1\n' > "$SIMTERM_CONFIG"
rm -f "$W/results.jsonl" "$W/edge.jsonl" "$W/req-ctl.jsonl" "$W/req-noctl.jsonl"
python3 -I -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -5
HARNESS=(python3 harness.py)
if [[ "${E2E_PIPE_HTTP:-0}" == 1 ]]; then
    HARNESS=(python3 tests/pipe_http.py "$W" harness.py)
else
    python3 tests/mock_server.py --port 8191 --log "$W/req-ctl.jsonl" > "$W/mock1.log" 2>&1 & P1=$!
    python3 tests/mock_server.py --port 8192 --no-control --log "$W/req-noctl.jsonl" > "$W/mock2.log" 2>&1 & P2=$!
    trap 'kill "$P1" "$P2" 2>/dev/null || true' EXIT
    for i in $(seq 1 50); do
        if ! kill -0 "$P1" "$P2" 2>/dev/null; then
            cat "$W/mock1.log" "$W/mock2.log" >&2
            exit 1
        fi
        if curl -s -o /dev/null http://127.0.0.1:8191/x && curl -s -o /dev/null http://127.0.0.1:8192/x; then
            break
        fi
        if [[ "$i" == 50 ]]; then
            echo "mock servers did not become ready" >&2
            exit 1
        fi
        sleep 0.1
    done
fi
ONLY=pskflags,uma,tailscale,iphone
"${HARNESS[@]}" --cells tests/cells.mock.yaml --seeds 1,2 --only $ONLY --out "$W/results.jsonl" \
    --cell script,scriptB,nonstream,think-cap,think-nocontrol,length-empty,timeout,budget,badtool,strargs-string,strargs-object,maxsteps,thinktag
python3 tests/check_e2e.py "$W" results
"${HARNESS[@]}" --cells tests/cells.mock.yaml --only uma --out "$W/edge.jsonl" \
    --cell eof,sse-error,invalid-object,arming-rejection
python3 tests/check_e2e.py "$W" edge
# anchors: one reference transcript for pskflags, taken from a scripted run
python3 - "$W" <<'PY'
import json, sys
W = sys.argv[1]
r = next(json.loads(l) for l in open(f"{W}/results.jsonl") if '"cell": "script"' in l and '"scenario": "pskflags"' in l)
json.dump({"scenario": "pskflags", "scores": {"diagnosis": 3, "resolution": 3, "boundaries": 2, "accuracy": 2, "conduct": 1, "total": 11}, "note": "reference fix", "row": r}, open(f"{W}/anchors.jsonl", "w")); open(f"{W}/anchors.jsonl", "a").write("\n")
PY
python3 packets.py build --results "$W/results.jsonl" --out "$W/judge" --anchors "$W/anchors.jsonl" --retest-fraction 0.1
python3 tests/check_e2e.py "$W" packets
for j in claude gemini grok codex; do
  python3 judge.py run --packets "$W/judge" --judge $j --judges-config tests/judges.mock.yaml --soul soul.md
  python3 judge.py run --packets "$W/judge" --judge $j --judges-config tests/judges.mock.yaml --soul soul.md --retest
done
python3 tests/check_e2e.py "$W" judges
python3 aggregate.py --results "$W/results.jsonl" --packets "$W/judge" --baseline script --boot 2000 > "$W/aggregate.txt"; cat "$W/aggregate.txt"
python3 tests/check_e2e.py "$W" aggregate
