#!/bin/bash
# on the bench: rep.sh VER N : N more Qwen4 runs, each after 45 s of empty idle, with the busiest processes and disk reads each second
V=$1; O=$HOME/work/p40-kit/rep-$V-$(date +%H%M); mkdir -p $O
( while :; do echo "## $(date +%T) load $(cut -d' ' -f1 /proc/loadavg) $(awk '$3=="nvme0n1"{print "rd",$6,"wr",$10}' /proc/diskstats)"; top -b -d 0.9 -n 2 -w 150 | awk '/^top/{b++} b==2&&$9+0>8{print $9,$12,$13}' | head -7; done ) > $O/cpu.txt & L=$!
trap 'kill $L; echo REP_DONE >> $O/log' EXIT
cd $HOME/engines/strata-w0
for i in $(seq $2); do sleep 45; VER=$V JOBS=q4-iq4nl-mtp bash run_p40_go.sh > $O/run$i.out 2>&1; D=$(ls -dt runs/p40-$V-* | head -1); echo "run$i $D rc=$? $(grep -E 'DECODE_ONE' $D/q4-iq4nl.log | grep -o 'tg=[0-9.]*' | tr '\n' ' ') $(grep -oE 'median_tg=[0-9.]*' $D/q4-iq4nl.log)" >> $O/log; done
