#!/bin/bash
# usage: run41.sh "name|build|env|depths" ...   card 41 only, production stays up
cd $HOME/work/pp1229; OF=$HOME/GPU_OWNER; TAG="also 41:00.0: home3 strata prefill test"
[[ "$(head -1 $OF)" == "serving qwen4"* ]] && ! grep -q '41:00' $OF || { echo "owner:"; cat $OF; exit 1; }
exec 9>$HOME/engines/gpu2.flock; flock -n 9 || { echo "41 locked"; exit 1; }
trap 'sed -i "/^$TAG/d" $OF' EXIT; echo "$TAG $(date -Iseconds)" >> $OF; rm -f STOP
for a in "$@"; do IFS='|' read -r n b e d <<< "$a"; [ -f STOP ] && break; for w in $(seq 30); do A=$(awk "/MemAvailable/{print int(\$2/1024)}" /proc/meminfo); [ $A -ge 7000 ] && break; sleep 2; done; [ $A -ge 7000 ] || { echo "SKIP $n: only $A MB free"; continue; }; echo "=== $n $(date +%T)"
 sudo -n systemd-run -q --wait --pipe --collect --unit=pp-run --uid=dino --gid=users --setenv=HOME=/home/dino -p MemoryMax=4G -p MemorySwapMax=0 -p OOMScoreAdjust=1000 -p RuntimeMaxSec=1500 -p WorkingDirectory=/home/dino/work/pp1229 $HOME/engines/strata-venv/bin/python arm41.py "$n" "$b" "$e" "$d" 9>&- 2>&1; done
echo "xid $(sudo -n dmesg | grep -ciE 'xid')"; echo RUNS_DONE $(date +%T)
