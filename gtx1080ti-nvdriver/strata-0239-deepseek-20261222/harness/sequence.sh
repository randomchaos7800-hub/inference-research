#!/bin/bash
# The whole measurement, unattended, once card 0 is healthy. Each step is its own card 0 window; a failed step stops the sequence.
# Run:  cd ~/engines/strata-0239-dsv41 && setsid nohup harness/sequence.sh > runs/sequence.out 2>&1 &
B=/home/dino/engines/strata-0239-dsv41; H=$B/harness; F=$HOME/engines/card0.flock
w() { local name=$1; shift; flock $F $H/window.sh $name $H/run1.sh $name "$@" > $B/runs/$name.out 2>&1; local rc=$?; echo "$(date -Is) SEQ $name rc=$rc $(grep -h "MEDIAN\|ERROR" $B/runs/$name.out | tr "\n" " " | cut -c1-300)"; return $rc; }
w s1-smoke-shipped-off warm shipped off || { echo "SEQ_STOP: the shipped engine did not answer one short request on one card. If the card is now wedged, reboot, then run: harness/sequence-src61.sh"; exit 1; }
w s2-shipped-off warm,decode,p1216,long4k,long16k shipped off || exit 2
w s3-shipped-on warm,decode,decode0,p1216,long4k,long16k shipped on || exit 3
w s4-shipped-on-b warm,decode shipped on || exit 4
w s5-shipped-off-b warm,decode shipped off || exit 5
w s6-src61-off warm,decode,long4k src61 off || exit 6
echo "$(date -Is) SEQ one-card done; two-card run is separate (production down): flock $F $H/twocard.sh t1-2card-default warm,decode,decode0,p1216,long4k1 -- <argv from run1.sh with --gpus 0,1>"
