#!/bin/bash
# on the bench: v3.6 power check. two Qwen4 runs, then the 30B with 25 s idle while loaded; link and sensors every second the whole time, idle before, between and after
V=${1:-v36}; T=$HOME/work/p40-kit/check-$V-$(date +%H%M); mkdir -p $T; S=/sys/bus/pci/devices/0000:0b:00.0
( echo time,temp,core,mem,uW,util,link,width,state; while :; do h=$(echo $S/hwmon/hwmon*); r(){ cat $h/$1 2>/dev/null; }; echo "$(date +%T),$(r temp1_input),$(r gpc_clock_mhz),$(r mem_clock_mhz),$(r power1_average),$(r gpu_util_pct),$(cat $S/current_link_speed),$(cat $S/current_link_width),$(cat $S/power_state 2>/dev/null)"; sleep 1; done ) > $T/link.csv & L=$!
trap 'kill $L; echo CHECK_DONE >> $T/check.log' EXIT
sleep 12
cd $HOME/engines/strata-w0
for i in 1 2; do VER=$V JOBS=q4-iq4nl-mtp bash run_p40_go.sh > $T/run$i.out 2>&1; echo "run$i $(ls -dt runs/p40-$V-* | head -1) rc=$?" >> $T/check.log; [[ $i = 1 ]] && sleep $((61-$(date +%-S))); done
sleep 10; cd $HOME/work/nemotron120
IDLE_S=25 VER=n30-$V LL=$HOME/llama.cpp-p40/build M=$HOME/models/tom-nemotron35-lightning/nemotron-3.5-lightning-30b-a3b-PF-Q4_1.gguf bash run_ll.sh > $T/run3.out 2>&1; echo "run3 rc=$?" >> $T/check.log
sleep 15
