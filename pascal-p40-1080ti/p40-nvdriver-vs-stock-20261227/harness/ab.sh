#!/bin/bash
# on the bench: ab.sh VER : same order as the v3.6.2 test: 60 s idle, power check (2 runs + 30B), 60 s idle, 2 more runs. CPU and disk logged each second throughout
V=$1; cd $HOME/work/p40-kit; C=$HOME/work/p40-kit/cpu-$V-$(date +%H%M).txt
( while :; do echo "## $(date +%T) load $(cut -d' ' -f1 /proc/loadavg) $(awk '$3=="nvme0n1"{print "rd",$6,"wr",$10}' /proc/diskstats)"; top -b -d 0.9 -n 2 -w 150 | awk '/^top/{b++} b==2&&$1+0>0&&$9+0>8{print $9,$12,$13}' | head -7; done ) > $C & L=$!
trap 'kill $L; echo ALL_DONE >> ab-'$V'.log' EXIT
bash idle.sh $V > ab-$V.log 2>&1; bash v36.sh $V > $V.out 2>&1; bash idle.sh ${V}after >> ab-$V.log 2>&1; bash rep.sh $V 2 > rep.out 2>&1
