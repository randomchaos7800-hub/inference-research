#!/bin/bash
# NemoChonk Ultra, last night's tuned flags, on 41 (node 1) at DDR4-2666 + NUMA. Order: default cores, node 1 cores, node 1 cores, default cores. Production off, at most 30 min.
W=$HOME/work/ultra2666; L=$W/logs-$(date +%H%M); mkdir -p $L; cd $HOME/engines/strata-t26; T=$PWD; T0=$(date +%s); END=$((T0+1700)); O=$HOME/GPU_OWNER; TAG="home3 ultra rerun"; PY=$HOME/engines/strata-venv/bin/python
say(){ echo "$(date +%T) $*" | tee -a $L/win.log; }
eng(){ local d; for d in /proc/[0-9]*; do [[ "$(readlink $d/exe 2>/dev/null)" == $T/nemo/*/ncx ]] && echo ${d#/proc/}; done; }
stopk(){ local p; p=$(eng); [[ -n "$p" ]] && { kill -TERM $p; sleep 4; p=$(eng); [[ -n "$p" ]] && kill -KILL $p; }; }
fin(){ kill $SM 2>/dev/null; stopk; [[ "$(head -1 $O)" == "$TAG"* ]] && echo "free $(date -Is)" > $O; $HOME/bin/bench-serve on 2>&1 | tail -1 | cut -c1-120; say "production $(systemctl is-active llama-qwen4), owner $(cat $O), off for $(( $(date +%s)-T0 )) s"; echo WINDOW_DONE >> $L/win.log; }
[[ "$(head -1 $O)" == "serving qwen4"* && $(grep -c . $O) = 1 ]] || { echo "owner is not production alone:"; cat $O; exit 1; }
[[ -e STOP ]] && { echo "STOP file is set in $T"; exit 1; }
SM=; trap fin EXIT; trap 'exit 143' TERM INT HUP
$HOME/bin/bench-serve off > $L/off.txt 2>&1; [[ "$(head -1 $O)" == free* || -z "$(head -1 $O)" ]] || { say "owner after stop: $(cat $O)"; exit 1; }; echo "$TAG $(date -Is)" > $O; say "production off"
H=$(echo /sys/bus/pci/devices/0000:41:00.0/hwmon/hwmon*)
( echo time,temp,core,mem,uW,util; while sleep 1; do x=$(cat $H/temp1_input 2>/dev/null); echo "$(date +%T),$x,$(cat $H/gpc_clock_mhz 2>/dev/null),$(cat $H/mem_clock_mhz 2>/dev/null),$(cat $H/power1_average 2>/dev/null),$(cat $H/gpu_util_pct 2>/dev/null)"
  [[ "$x" =~ ^[0-9]+$ && $x -ge 84000 || $(date +%s) -gt $((END+200)) ]] && { echo "$(date +%T) STOPPED temp=$x" >> $L/win.log; touch $L/STOP; p=$(eng); [[ -n "$p" ]] && kill -TERM $p; }; done ) > $L/gpu.csv & SM=$!
[[ -e $HOME/models/maya/nemochonk/Maya-S ]] && { say "P40 alone, Maya"; timeout 420 bash $HOME/work/maya3/p40alone.sh $L 2>&1 | tee -a $L/win.log; }
while IFS=$'\t' read -r c j <&3; do [[ -e $L/STOP || $((END-$(date +%s))) -lt 200 ]] && { say "skip"; continue; }
  n=$(sed -E 's/.*"name": "([^"]+)".*/\1/' <<<"$j"); [[ $c = all ]] && c=0-23
  for i in $(seq 40); do x=$(cat $H/temp1_input 2>/dev/null); [[ -z "$x" || $x -le 60000 ]] && break; sleep 3; done
  say "RUN $n cores $c, free per node MB: $(awk '/MemFree/{printf "%d ",$4/1024}' /sys/devices/system/node/node*/meminfo)"
  taskset -c $c $PY -u arm_tr.py "$j" > $L/$n.out 2>&1 < /dev/null & a=$!
  # what the engine really uses: threads per allowed-core list, and its memory per node
  ( for i in $(seq 60); do sleep 3; grep -q decode2 $L/$n.out && break; done; p=$(eng | head -1); [[ -n "$p" ]] && { echo "threads by allowed cores:"; grep -h Cpus_allowed_list /proc/$p/task/*/status | sort | uniq -c; echo "last core used:"; ps -L -o psr=,pcpu= -p $p | sort -k2 -rn | head -14 | tr '\n' ';'; echo; awk '{for(i=1;i<=NF;i++){if($i~/^N0=/)a+=substr($i,4);if($i~/^N1=/)b+=substr($i,4)}}END{print "4K pages node0",a,"node1",b}' /proc/$p/numa_maps; } > $L/$n-placement.txt 2>&1 )
  wait $a; say "$n rc=$?"; cut -c1-200 $L/$n.out | tee -a $L/win.log; cat $L/$n-placement.txt | cut -c1-300 | tee -a $L/win.log
done 3< $W/plan.txt
