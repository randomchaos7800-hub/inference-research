#!/bin/bash
# Home 1's window 2026-12-27: production off, Ultra retest, production back. Production returns no later than 17 min after the stop, whatever happens.
T=$HOME/engines/strata-t26; cd $T
[[ -x nemo/pr11385b/ncx ]] || { echo "not built"; exit 1; }
up(){ systemctl is-active -q llama-qwen4 || sudo -n systemctl start llama-qwen4; }
( sleep 1020; touch $T/STOP; pkill -KILL -f "^$T/nemo/[^ ]*/ncx "; sleep 2; up; echo "GUARD fired $(date +%T)" ) & G=$!
trap 'up' EXIT; trap 'exit 143' TERM INT HUP
echo "PROD STOP $(date +%T)"; sudo -n systemctl stop llama-qwen4 || exit 1
for i in $(seq 20); do [[ $(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo) -gt 52000 ]] && break; sleep 1; done
LIM=840 bash run_85b.sh off plan_85b_off.jsonl
for i in $(seq 15); do pgrep -f "^$T/nemo/[^ ]*/ncx " >/dev/null || break; sleep 1; done
up; echo "PROD START $(date +%T)"
for i in $(seq 120); do [[ $(curl -s -o /dev/null -w '%{http_code}' -m 3 http://BENCH:8040/health) = 200 ]] && { echo "HEALTH 200 $(date +%T)"; break; }; sleep 2; done
pkill -P $G; kill $G 2>/dev/null; echo "WINDOW DONE $(date +%T)"
