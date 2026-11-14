#!/usr/bin/env bash
# usage: bench.sh LABEL MODEL [extra llama-server args...]  -> appends results.jsonl
set -u
D=~/models/q38/bench; L=$1; M=$2; shift 2
BIN=${BIN:-$HOME/opt/llama.cpp-b12373/llama-b12373/llama-server}
PORT=8091
$BIN -m "$M" --host 127.0.0.1 --port $PORT -ngl 99 -fa on --jinja -np 1 -c ${CTX:-32768} -t 8 --reasoning off --no-warmup "$@" > "$D/log-$L.txt" 2>&1 &
PID=$!
for i in $(seq 1 180); do curl -sf localhost:$PORT/health >/dev/null && break; kill -0 $PID 2>/dev/null || { echo "{\"label\":\"$L\",\"error\":\"server died\"}" >> $D/results.jsonl; tail -5 "$D/log-$L.txt"; exit 1; }; sleep 2; done
P1="Write a 400-word explanation of how a heat pump works, for a homeowner."
P2="Write a Python function that parses an nginx access log line into a dict, with a docstring and three unit tests."
P3="Explain the difference between a mutex and a semaphore, with a short real-world analogy for each, then list five common concurrency bugs."
req() { curl -s localhost:$PORT/v1/chat/completions -H "Content-Type: application/json" -d "{\"messages\":[{\"role\":\"user\",\"content\":\"$1\"}],\"max_tokens\":${N:-300},\"temperature\":0.7,\"top_p\":0.8,\"top_k\":20}"; }
req "Say hi." > /dev/null
for p in "$P1" "$P2" "$P3"; do
  req "$p" | python3 -c "
import json,sys
r=json.load(sys.stdin); t=r.get(\"timings\",{})
print(json.dumps({\"label\":\"$L\",\"tps\":round(t.get(\"predicted_per_second\",0),2),\"n\":t.get(\"predicted_n\"),\"draft_n\":t.get(\"draft_n\"),\"draft_acc\":t.get(\"draft_n_accepted\"),\"pp_tps\":round(t.get(\"prompt_per_second\",0),1),\"head\":r[\"choices\"][0][\"message\"][\"content\"][:80]}))" | tee -a $D/results.jsonl
done
kill $PID; wait $PID 2>/dev/null
