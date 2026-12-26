#!/bin/bash
# PR #11000 / #11018 rerun on the merged commits. Card 0 only. Does not touch card 1, or qwen4-play; adds and removes one line in GPU_OWNER.
set -u
B=/home/dino/engines/strata-glimmer-pr; O=$B/r1225/gpu; mkdir -p $O
exec 9>$HOME/engines/card0.flock; flock -n 9 || { echo "card0 locked"; exit 1; }
used=$(nvidia-smi -i 0 --query-gpu=memory.used --format=csv,noheader,nounits)
[[ "$used" -lt 200 ]] || { echo "card 0 busy: $used MiB"; exit 1; }
MODEL=/home/dino/models/muse-glimmer15/gsq/Muse-Glimmer-1.5-30B-GSQ-RCO-IQ2_XS.gguf
NEW=$(echo $B/out-m44-pr1/*-cuda12); OLD=$(echo $B/out-m44-old/*-cuda12)
UT=$B/build-m44-ut-ut/glimmer_unit_tests; UTM=$B/build-m44-ut-main/glimmer_unit_tests
CL=/home/dino/cuda-12.9/targets/x86_64-linux/lib
LAUNCH="sudo -n /usr/bin/python3 /home/dino/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --user 1000:1000 --"
OF=$HOME/GPU_OWNER; TAG="card 0: home3 strata test"
[[ "$(nvidia-smi -i 0 --query-gpu=pci.bus_id --format=csv,noheader)" == 00000000:01:00.0 ]] || { echo "card 0 is not 01:00.0"; exit 1; }
[[ "$(head -1 $OF)" == "serving qwen4"* ]] || { echo "unexpected owner: $(head -1 $OF)"; exit 1; }
rm -f $O/results.txt
ours(){ for d in /proc/[0-9]*; do e=$(readlink $d/exe 2>/dev/null); case "$e" in $UT|$UTM|$NEW/strata-glimmer|$OLD/strata-glimmer) echo ${d#/proc/};; esac; done; }
fin(){ kill $WD 2>/dev/null; p=$(ours); [[ -n "$p" ]] && { kill -CONT $p; kill -TERM $p; }; sed -i "/^$TAG/d" $OF; echo "$(date -Is) owner now: $(cat $OF)" | tee -a $O/results.txt; }
( exec 9>&-; st=0; while sleep 2; do g=$(nvidia-smi -i 0 --query-gpu=temperature.gpu --format=csv,noheader,nounits); echo "$(date +%T) $g" >> $O/temps.txt
  if [[ $g -ge 83 && $st = 0 ]]; then p=$(ours); [[ -n "$p" ]] && kill -STOP $p && st=1 && echo "PAUSE $g" >> $O/results.txt
  elif [[ $g -le 72 && $st = 1 ]]; then p=$(ours); [[ -n "$p" ]] && kill -CONT $p; st=0; echo "RESUME $g" >> $O/results.txt; fi; done ) & WD=$!
trap fin EXIT; trap 'exit 143' TERM INT HUP
echo "$TAG $(date -Iseconds)" >> $OF; cat $OF
{ date -Is; uname -r; lsmod | grep -i nvidia; nvidia-smi -L; sha256sum $UT $UTM $NEW/strata-glimmer $OLD/strata-glimmer; cat $B/r1225/sha.txt; } > $O/env.txt 2>&1
r(){ n=$1; lib=$2; envs=$3; shift 3
  g=$(nvidia-smi -i 0 --query-gpu=temperature.gpu --format=csv,noheader,nounits); [[ "$g" -ge 83 ]] && { echo "HOT $g, stop"; exit 1; }
  echo "$envs $*" > $O/$n.cmd
  $LAUNCH /bin/bash -c "export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=0 LD_LIBRARY_PATH=$lib $envs; timeout 300 $*" > $O/$n.out 2> $O/$n.err 9>&-; rc=$?
  echo "$(date -Is) $n rc=$rc temp=$g $(grep -ahE 'tok_s=|ALL TESTS|FAIL' $O/$n.out $O/$n.err | tail -1 | cut -c1-200)" | tee -a $O/results.txt; }
r ut-main $CL "" $UTM
r ut-pr $CL "" $UT
r ut-pr-dp4a0 $CL GLIMMER_SM61_DP4A=0 $UT
r pkg-old-1tok $OLD "" $OLD/strata-glimmer --model $MODEL --ctx 4096 --max-tokens 1 --ids 200000 --no-tc16
r pkg-new-1tok $NEW "" $NEW/strata-glimmer --model $MODEL --ctx 4096 --max-tokens 1 --ids 200000 --no-tc16
r pkg-new-256 $NEW "" $NEW/strata-glimmer --model $MODEL --ctx 32768 --max-tokens 256 --temp 0 --ids $B/exp/d0.ids
sudo -n dmesg 2>/dev/null | grep -iE 'xid|rmapi.*(error|timeout)' | tail -5 > $O/dmesg.txt
echo DONE | tee -a $O/results.txt
