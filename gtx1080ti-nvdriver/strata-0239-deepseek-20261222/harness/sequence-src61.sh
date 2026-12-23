#!/bin/bash
# Fallback if the shipped CUDA 12 engine hangs or crashes on the 1080 Ti: the same tag built from source for sm_61 only.
B=/home/dino/engines/strata-0239-dsv41; H=$B/harness; F=$HOME/engines/card0.flock
w() { local name=$1; shift; flock $F $H/window.sh $name $H/run1.sh $name "$@" > $B/runs/$name.out 2>&1; local rc=$?; echo "$(date -Is) SEQ $name rc=$rc $(grep -h "MEDIAN\|ERROR" $B/runs/$name.out | tr "\n" " " | cut -c1-300)"; return $rc; }
w f1-smoke-src61-off warm src61 off || { echo "SEQ_STOP: the sm_61 source build did not answer either"; exit 1; }
w f2-src61-off warm,decode,p1216,long4k,long16k src61 off || exit 2
w f3-src61-on warm,decode,decode0,p1216,long4k src61 on || exit 3
