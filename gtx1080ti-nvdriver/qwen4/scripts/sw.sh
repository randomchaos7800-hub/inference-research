#!/bin/bash
# usage: sw.sh "extra args" ctx:K ...
EX=$1; shift
cd ~
export RUNNER="$HOME/crun.sh build server"
MD=~/llama/models/qwen4/UD-IQ4_NL/Qwen4-35B-A3B-UD-IQ4_NL-00001-of-00002.gguf
for cfg in "$@"; do c=${cfg%:*}; k=${cfg#*:}; N=sw_${c}_${k}
 echo "##### ctx=$c K=$k $EX"
 nohup $RUNNER -m $MD -ngl 99 -fa on --host 127.0.0.1 --port 8099 --parallel 1 --no-webui -c $c --n-cpu-moe $k -t 8 $EX > q4logs/$N.log 2>&1 &
 ok=0; for i in $(seq 1 150); do curl -s localhost:8099/health | grep -q ok && { ok=1; break; }; pgrep -f "[b]in/llama-server" >/dev/null || break; sleep 3; done
 if [ $ok = 1 ]; then python3 cli.py short 64 1 | grep -E "run"; python3 cli.py long 16 1 | grep -E "run"; pgrep -f "[b]in/llama-server" >/dev/null && echo FIT_OK || echo CRASHED_AFTER; else grep -iE "out of memory|failed to allocate|error" q4logs/$N.log | head -n 2 | cut -c1-160; echo NOFIT; fi
 ./stop.sh >/dev/null; sleep 3
done
