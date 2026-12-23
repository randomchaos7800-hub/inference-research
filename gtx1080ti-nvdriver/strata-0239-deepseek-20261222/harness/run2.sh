#!/bin/bash
# Two-card run with the planner argv for 2 x 11 GiB (dsv41_fit.launch_plan(model, 11.0, 62.0, gpus=2)). PRODUCTION GOES DOWN for the window.
# Usage: flock ~/engines/card0.flock harness/run2.sh NAME STEPS on|off
B=/home/dino/engines/strata-0239-dsv41; G=/home/dino/models/dsv41-1214-gsq; NAME=$1; STEPS=$2; DS=$3
A="--model $G/DeepSeek-V4.1-Flash-1214-GSQ-RCO-IQ1_S-00001-of-00005.gguf --max-context 131072 --eos 1 --gpus 0,1 --engram $G/DeepSeek-V4.1-Flash-1214-Engram-IQ4_NL.gguf"
if [[ $DS == on ]]; then A="$A --dspark-gguf $G/dspark-DeepSeek-V4.1-Flash-1214-MXFP4.gguf --dspark auto"; else A="$A --dspark off"; fi
A="$A --mmproj $G/mmproj-DeepSeek-V4.1-Flash-1214-Q8_0.gguf --vision-mode cpu"
exec $B/harness/twocard.sh $NAME "$STEPS" -- $A
