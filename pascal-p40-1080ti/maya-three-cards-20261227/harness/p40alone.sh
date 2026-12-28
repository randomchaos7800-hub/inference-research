#!/bin/bash
# Maya-S on the P40 alone (only the P40 visible, so its number is 0). Called inside the Ultra window: production is already off. usage: p40alone.sh LOGDIR
L=$1; M=$HOME/maya-1244; W=$HOME/work/maya3; H=$(echo /sys/bus/pci/devices/0000:0b:00.0/hwmon/hwmon*)
eng(){ local d; for d in /proc/[0-9]*; do [[ "$(readlink $d/exe 2>/dev/null)" == $M/build/maya-nemochonk* ]] && echo ${d#/proc/}; done; }
killm(){ pkill -TERM -f "^$M/.venv/bin/python .*maya.py"; local p; p=$(eng); [[ -n "$p" ]] && kill -TERM $p; sleep 4; p=$(eng); [[ -n "$p" ]] && kill -KILL $p; sleep 1; }
trap 'kill $G 2>/dev/null; killm 2>/dev/null' EXIT; trap 'exit 143' TERM INT HUP
( while sleep 1; do x=$(cat $H/temp1_input 2>/dev/null); echo "$(date +%T),$x,$(cat $H/power1_average 2>/dev/null)"; [[ "$x" =~ ^[0-9]+$ && $x -ge 80000 ]] && { echo "TOO HOT"; p=$(eng); [[ -n "$p" ]] && kill -TERM $p; }; done ) > $L/p40alone-gpu.csv & G=$!
python3 - $L <<'PY'
import json,sys,os
L=sys.argv[1]; c=json.load(open(os.path.expanduser("~/maya-1244/maya-nemochonk-maya-s.json"))); a=c["args"]
a[a.index("--gpus")+1]="0"; a[a.index("--drafting")+1]="off"; c["gpu"]=[0]; c["log"]=f"{L}/p40alone-engine.log"; c["installer"]["drafting"]="off"
json.dump(c,open(f"{L}/p40alone.json","w"),indent=1)
PY
( cd $M; exec sudo -n env MAYA_UPDATE_CHECK=0 HF_HUB_DISABLE_TELEMETRY=1 HOME=$HOME PATH=$HOME/cuda-12.9/bin:$PATH LD_LIBRARY_PATH=$HOME/cuda-12.9/targets/x86_64-linux/lib:$HOME/cuda-12.9/lib64 \
  python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:0b:00.0 --user 1000:1000 -- $M/.venv/bin/python $M/maya.py --config $L/p40alone.json --port 8092 ) > $L/p40alone-server.log 2>&1 < /dev/null &
for i in $(seq 120); do sleep 1; grep -q "ready in" $L/p40alone-engine.log 2>/dev/null && curl -s -o /dev/null -m 2 http://127.0.0.1:8092/v1/models && break; [[ $i -gt 15 && -z "$(eng)" ]] && break; done
grep -h "ready in" $L/p40alone-engine.log | cut -c1-330 || tail -4 $L/p40alone-engine.log
grep -q "ready in" $L/p40alone-engine.log && timeout 260 python3 $W/ask.py $L/p40alone-answers.json; grep -h "serve: prompt" $L/p40alone-engine.log | cut -c1-170
