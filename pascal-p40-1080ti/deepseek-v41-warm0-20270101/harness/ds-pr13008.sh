#!/bin/bash
# NOTE 01-02: the Xid count in the last line is unreliable once the kernel log buffer is full. Use: journalctl -k --since START | grep -ciE "xid|dead0002"
# ds.sh NAME CARD STEPS N "ENV" [extra engine args]: one DeepSeek V4.1 start, our builds of PR 13008 (BIN=pr) or its base v0.2.48 (BIN=base), CUDA libraries from the 0.1.99 cuda12 package, DSpark off, vision on CPU, 131072 context as on 12-22
R=~/work/r0102; LIB=~/work/r0101/dsv41; BIN=${BIN:?pr or base}; G=~/models/dsv41-1214-gsq; NAME=$1; CARD=$2; STEPS=$3; N=$4; E=$5; shift 5
L=gpu2; [[ $CARD == 0b ]] && L=gpu1; exec 9>~/engines/$L.flock; flock -n 9 || { echo "$CARD locked"; exit 1; }
M=$G/DeepSeek-V4.1-Flash-1214-GSQ-RCO-IQ1_S-00001-of-00005.gguf
mkdir -p $R/ds/$NAME; n0=$(sudo -n dmesg | wc -l)
CARD=$CARD timeout ${LIMIT:-900} ~/engines/strata-0239-dsv41/pkg-control/python/bin/python3 $R/ds.py --bin $R/$BIN/strata-dsv41 --libdir $LIB --env "$E" --gpus 1 --ready-timeout 300 --n $N --out $R/ds/$NAME --model $M --steps "$STEPS" -- \
 --model $M --max-context 131072 --eos 1 --engram $G/DeepSeek-V4.1-Flash-1214-Engram-IQ4_NL.gguf --dspark off --mmproj $G/mmproj-DeepSeek-V4.1-Flash-1214-Q8_0.gguf --vision-mode cpu "$@"
echo "rc=$?"; sudo -n dmesg | tail -n +$((n0+1)) | tail -30 > $R/ds/$NAME/dmesg.txt; grep -ci "xid\|dead0002" $R/ds/$NAME/dmesg.txt; grep "ds4:" $R/ds/$NAME/engine.log | tail -12
