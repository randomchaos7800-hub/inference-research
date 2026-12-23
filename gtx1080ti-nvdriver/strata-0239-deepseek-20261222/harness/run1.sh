#!/bin/bash
# One-card run on card 0. Usage: run1.sh NAME STEPS shipped|src61 on|off [extra engine args]
B=/home/dino/engines/strata-0239-dsv41; G=/home/dino/models/dsv41-1214-gsq
NAME=$1; STEPS=$2; KIND=$3; DS=$4; shift 4
M=$G/DeepSeek-V4.1-Flash-1214-GSQ-RCO-IQ1_S-00001-of-00005.gguf
if [[ $KIND == shipped ]]; then BIN=$B/pkg-dsv41/strata-dsv41; LIB=$B/pkg-dsv41; else BIN=$B/build-sm61/strata-dsv41; LIB=/home/dino/cuda-12.9/targets/x86_64-linux/lib:/home/dino/cuda-12.9/lib64; fi
# argv as terminal/strata_control/dsv41_fit.launch_plan(model, 11.0, 62.0) builds it for one 11 GiB card
A="--model $M --max-context 131072 --eos 1 --engram $G/DeepSeek-V4.1-Flash-1214-Engram-IQ4_NL.gguf"
if [[ $DS == on ]]; then A="$A --dspark-gguf $G/dspark-DeepSeek-V4.1-Flash-1214-MXFP4.gguf --dspark auto"; else A="$A --dspark off"; fi
A="$A --mmproj $G/mmproj-DeepSeek-V4.1-Flash-1214-Q8_0.gguf --vision-mode cpu"
exec $B/pkg-control/python/bin/python3 $B/harness/bench.py --bin $BIN --libdir $LIB --env "${DSV41_ENV:-}" --gpus 1 --out $B/runs/$NAME --model $M --steps "$STEPS" -- $A "$@"
