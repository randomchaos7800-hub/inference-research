#!/bin/bash
# Production off, Maya-S on both 1080 Tis (v1.2.44, v1.2.33, v1.2.33, v1.2.44), then one card if time allows. Production is back within 43 min whatever happens.
W=$HOME/work/maya-tr; L=$W/logs; cd $W; T0=$(date +%s); STOPT=$((T0+2400))
say(){ echo "$(date +%T) $*"; }
left(){ echo $((STOPT-$(date +%s))); }
K="^$HOME/maya(-1244)?/build/maya-nemochonk "
kille(){ pkill -TERM -f "$K"; sleep 4; pkill -KILL -f "$K"; pkill -KILL -f "maya.py (--bench|--setup)"; }
up(){ [ "$(systemctl is-active llama-qwen4)" = active ] && return; head -1 ~/GPU_OWNER | grep -q "^home3 maya" && /usr/local/bin/gpu-owner-ctl release "home3 maya" 2>/dev/null; head -1 ~/GPU_OWNER | grep -q "^home3 maya" && echo free > ~/GPU_OWNER; sudo -n systemctl start llama-qwen4; }
( sleep 2460; touch $W/STOP; kille; sleep 2; up; echo "GUARD fired $(date +%T)" ) & G=$!
rm -f STOP
# watcher: 80 C on either card, or the P40 opening, ends the work
( while :; do a=$(cat /sys/class/hwmon/hwmon1/temp1_input 2>/dev/null); b=$(cat /sys/class/hwmon/hwmon3/temp1_input 2>/dev/null); p=$(cat /sys/class/hwmon/hwmon2/temp1_input 2>/dev/null)
  echo "$(date +%T) $a $b p40=${p:-closed} $(awk "/MemAvailable/{print int(\$2/1024)}" /proc/meminfo)" >> $L/watch.log
  if [ "${a:-0}" -ge 80000 ] || [ "${b:-0}" -ge 80000 ] || [ -n "$p" ]; then echo "$(date +%T) WATCH STOP a=$a b=$b p40=$p"; touch $W/STOP; kille; fi; sleep 2; done ) & M=$!
trap "kille 2>/dev/null; up; kill $M 2>/dev/null; pkill -P $G; kill $G 2>/dev/null" EXIT; trap "exit 143" TERM INT HUP
sudo -n dmesg | grep -E "Xid|NVRM|nvidia_rs" | tail -5 > $L/dmesg-before.txt; sudo -n dmesg | wc -l > $L/dmesg-n
say PROD STOP; sudo -n systemctl stop llama-qwen4 || exit 1
echo "home3 maya $(date -Iseconds)" > ~/GPU_OWNER
for i in $(seq 25); do [ $(awk "/MemAvailable/{print int(\$2/1024)}" /proc/meminfo) -gt 54000 ] && break; sleep 1; done
say "mem $(awk "/MemAvailable/{print int(\$2/1024)}" /proc/meminfo) MiB"
timeout 150 bash setup.sh two 0,1 maya-1244 > $L/setup-1244-two.log 2>&1; say "setup two rc=$?"
cp ~/maya-1244/maya-nemochonk-maya-s.json $L/config-1244-two.json
run(){ # tag dir one|two config need
  [ -e STOP ] && { say "skip $1: STOP"; return; }; [ $(left) -lt $5 ] && { say "skip $1: $(left)s left"; return; }
  say "RUN $1 start, $(left)s left, load $(cut -d" " -f1 /proc/loadavg)"
  ( cd $HOME/$2; timeout -k 10 $(left) bash $W/ns.sh $3 $HOME/$2/maya.sh --bench --plain --config $4 --bench-wait 6 ) > $L/$1.log 2>&1
  say "RUN $1 rc=$?"; cp $HOME/$2/.bench-logs/this-r1.log $L/$1-engine.log 2>/dev/null; cp $HOME/$2/maya-bench.txt $L/$1-bench.txt 2>/dev/null
  grep -E "decode \(writing|prompt reading|setup:|wall time" $L/$1.log; pgrep -f "$K" >/dev/null && { kille; }; }
C1=$HOME/maya/maya-nemochonk-maya-s.json; C2=$L/config-1244-two.json
run new-1 maya-1244 two $C2 420
run old-1 maya two $C1 420
run old-2 maya two $C1 420
run new-2 maya-1244 two $C2 420
run one-1 maya-1244 one $L/config-1244-one.json 480
kille 2>/dev/null; up; say PROD START
for i in $(seq 120); do [ "$(curl -s -o /dev/null -w "%{http_code}" -m 3 http://BENCH:8040/health)" = 200 ] && { say HEALTH 200; break; }; sleep 2; done
sudo -n dmesg | tail -n +$(($(cat $L/dmesg-n)+1)) > $L/dmesg-new.txt; say "new Xid lines: $(grep -c Xid $L/dmesg-new.txt)"; cat ~/GPU_OWNER
say WINDOW DONE $(( $(date +%s)-T0 ))s
