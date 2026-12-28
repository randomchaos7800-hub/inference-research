#!/bin/bash
# Maya-S on the P40 and both 1080 Tis, P2P off. Production goes off here and comes back whatever happens, within 35 min.
W=$HOME/work/maya3; L=$W/logs-$(date +%H%M); mkdir -p $L; cd $W; T0=$(date +%s); END=$((T0+1800)); M=$HOME/maya-1244; O=$HOME/GPU_OWNER; TAG="home3 maya three cards"
say(){ echo "$(date +%T) $*" | tee -a $L/win.log; }
eng(){ local d; for d in /proc/[0-9]*; do [[ "$(readlink $d/exe 2>/dev/null)" == $M/build/maya-nemochonk* ]] && echo ${d#/proc/}; done; }
killm(){ pkill -TERM -f "^$M/.venv/bin/python .*maya.py"; local p; p=$(eng); [[ -n "$p" ]] && kill -TERM $p; sleep 5; p=$(eng); [[ -n "$p" ]] && kill -KILL $p; sleep 2; }
t(){ cat /sys/bus/pci/devices/0000:$1:00.0/hwmon/hwmon*/$2 2>/dev/null; }
up(){ [[ "$(systemctl is-active llama-qwen4)" = active ]] && return; [[ "$(head -1 $O)" == "$TAG"* ]] && echo "free $(date -Is)" > $O; $HOME/bin/bench-serve on 2>&1 | tail -1 | cut -c1-120; }
fin(){ kill $SM 2>/dev/null; killm 2>/dev/null; up; say "production $(systemctl is-active llama-qwen4), owner $(cat $O), off for $(( $(date +%s)-T0 )) s"; echo WINDOW_DONE >> $L/win.log; }
[[ "$(head -1 $O)" == "serving qwen4"* && $(grep -c . $O) = 1 ]] || { echo "owner is not production alone:"; cat $O; exit 1; }
SM=; trap fin EXIT; trap 'exit 143' TERM INT HUP
sudo -n dmesg | wc -l > $L/dmesg-n; $HOME/bin/bench-serve off > $L/off.txt 2>&1; [[ "$(head -1 $O)" == free* || -z "$(head -1 $O)" ]] || { say "owner after stop: $(cat $O)"; exit 1; }; echo "$TAG $(date -Is)" > $O; say "production off"
( echo time,b,temp,core,mem,uW,util; while sleep 1; do for b in 0a 0b 41; do x=$(t $b temp1_input); echo "$(date +%T),$b,$x,$(t $b gpc_clock_mhz),$(t $b mem_clock_mhz),$(t $b power1_average),$(t $b gpu_util_pct)"
   lim=84000; [[ $b = 0b ]] && lim=80000; [[ "$x" =~ ^[0-9]+$ && $x -ge $lim ]] && { echo "$(date +%T) TOO HOT $b $x" >> $L/win.log; touch $L/STOP; p=$(eng); [[ -n "$p" ]] && kill -TERM $p; }; done
   [[ $(date +%s) -gt $((END+120)) ]] && { touch $L/STOP; p=$(eng); [[ -n "$p" ]] && kill -TERM $p; }; done ) > $L/gpu.csv & SM=$!
# all three cards; maya gpu ids follow PCI order: 0 = 0a, 1 = 0b (P40), 2 = 41
N=(--gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:0a:00.0 --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:0b:00.0 --gpu-node 2=/dev/nvidia-rs-rmapi-gpu2 --bdf 2=0000:41:00.0)
run(){ # tag, drafting, gpus, extra env
  [[ -e $L/STOP || $((END-$(date +%s))) -lt 420 ]] && { say "skip $1"; return; }
  python3 - $1 $2 $3 $L <<'PY'
import json,sys,os
tag,dr,g,L=sys.argv[1:]; c=json.load(open(os.path.expanduser("~/maya-1244/maya-nemochonk-maya-s.json"))); a=c["args"]
a[a.index("--gpus")+1]=g; a[a.index("--drafting")+1]=dr; c["gpu"]=[int(x) for x in g.split(",")]; c["log"]=f"{L}/{tag}-engine.log"; c["installer"]["drafting"]=dr
json.dump(c,open(f"{L}/{tag}.json","w"),indent=1)
PY
  say "RUN $1 ($4)"
  ( cd $M; exec sudo -n env MAYA_UPDATE_CHECK=0 HF_HUB_DISABLE_TELEMETRY=1 HOME=$HOME PATH=$HOME/cuda-12.9/bin:$PATH LD_LIBRARY_PATH=$HOME/cuda-12.9/targets/x86_64-linux/lib:$HOME/cuda-12.9/lib64 CUDA_DEVICE_ORDER=PCI_BUS_ID MAYA_NC_AR_P2P=0 MAYA_NC_PIPE_P2P=0 $4 \
    python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py "${N[@]}" --user 1000:1000 -- $M/.venv/bin/python $M/maya.py --config $L/$1.json --port 8092 ) > $L/$1-server.log 2>&1 < /dev/null &
  for i in $(seq 150); do sleep 1; grep -q "ready in" $L/$1-engine.log 2>/dev/null && curl -s -o /dev/null -m 2 http://127.0.0.1:8092/v1/models && break; [[ $i -gt 15 && -z "$(eng)" ]] && break; done
  say "$1 start: $(grep -h 'ready in' $L/$1-engine.log | cut -c1-330)"
  if grep -q "ready in" $L/$1-engine.log 2>/dev/null; then timeout 300 python3 ask.py $L/$1-answers.json 2>&1 | tee -a $L/win.log; else tail -5 $L/$1-server.log $L/$1-engine.log | cut -c1-300 | tee -a $L/win.log; fi
  killm; }
run split-nodraft off 0,1,2 "MAYA_NC_TP=0"
run tp3-nodraft off 0,1,2 "MAYA_NC_TP=1"
run split-auto auto 0,1,2 "MAYA_NC_TP=0"
run p40-alone off 1 "MAYA_NC_TP=0"
sudo -n dmesg | tail -n +$(($(cat $L/dmesg-n)+1)) > $L/dmesg-new.txt; say "Xid lines: $(grep -ci xid $L/dmesg-new.txt)"
