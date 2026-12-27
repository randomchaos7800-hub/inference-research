#!/bin/bash
# Production off, Maya-S on both 1080 Tis (v1.2.44, v1.2.33, v1.2.33, v1.2.44), then one card if time allows. Production is back within 43 min whatever happens.
W=$HOME/work/maya-tr; L=$W/logs; cd $W; T0=$(date -d "today 09:40:12" +%s); STOPT=$((T0+2400))
say(){ echo "$(date +%T) $*"; }
left(){ echo $((STOPT-$(date +%s))); }
K="^$HOME/maya(-1244)?/build/maya-nemochonk "
kille(){ pkill -TERM -f "$K"; sleep 4; pkill -KILL -f "$K"; pkill -KILL -f "maya.py (--bench|--setup)"; }
up(){ [ "$(systemctl is-active llama-qwen4)" = active ] && return; head -1 ~/GPU_OWNER | grep -q "^home3 maya" && /usr/local/bin/gpu-owner-ctl release "home3 maya" 2>/dev/null; head -1 ~/GPU_OWNER | grep -q "^home3 maya" && echo free > ~/GPU_OWNER; sudo -n systemctl start llama-qwen4; }
trap "kille 2>/dev/null; up; pkill -f \"^bash win.sh\"" EXIT; trap "exit 143" TERM INT HUP
say TAKEOVER; while pgrep -f "maya.py --bench" >/dev/null; do sleep 1; done; sleep 2; say new-1 ended
cp $HOME/maya-1244/.bench-logs/this-r1.log $L/new-1-engine.log; cp $HOME/maya-1244/maya-bench.txt $L/new-1-bench.txt; grep -E "decode .writing|prompt reading|setup:" $L/new-1.log
run(){ # tag dir one|two config need
  [ -e STOP ] && { say "skip $1: STOP"; return; }; [ $(left) -lt $5 ] && { say "skip $1: $(left)s left"; return; }
  say "RUN $1 start, $(left)s left, load $(cut -d" " -f1 /proc/loadavg)"
  ( cd $HOME/$2; timeout -k 10 $(left) bash $W/ns.sh $3 $HOME/$2/maya.sh --bench --plain --config $4 --bench-wait 6 ) > $L/$1.log 2>&1
  say "RUN $1 rc=$?"; cp $HOME/$2/.bench-logs/this-r1.log $L/$1-engine.log 2>/dev/null; cp $HOME/$2/maya-bench.txt $L/$1-bench.txt 2>/dev/null
  grep -E "decode \(writing|prompt reading|setup:|wall time" $L/$1.log; pgrep -f "$K" >/dev/null && { kille; }; }
C1=$HOME/maya/maya-nemochonk-maya-s.json; C2=$L/config-1244-two-auto.json
run auto-1 maya-1244 two $C2 360
run old-1 maya two $C1 360
run old-2 maya two $C1 360
run auto-2 maya-1244 two $C2 360
run one-1 maya-1244 one $L/config-1244-one.json 420
kille 2>/dev/null; up; say PROD START
for i in $(seq 120); do [ "$(curl -s -o /dev/null -w "%{http_code}" -m 3 http://BENCH:8040/health)" = 200 ] && { say HEALTH 200; break; }; sleep 2; done
sudo -n dmesg | tail -n +$(($(cat $L/dmesg-n)+1)) > $L/dmesg-new.txt; say "new Xid lines: $(grep -c Xid $L/dmesg-new.txt)"; cat ~/GPU_OWNER
say WINDOW DONE $(( $(date +%s)-T0 ))s
