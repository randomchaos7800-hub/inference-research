#!/bin/bash
# waits for the two files, then runs them one after the other on the P40. touch STOPDENSE to stop after the current model
cd ~/work/nemotron120; rm -f STOPDENSE; export LL=$HOME/llama.cpp-p40/build; M1=$HOME/models/dense-p40/qwen38_27b-pascal-Q4_K_M.gguf; M2=$HOME/models/dense-p40/gemma4_31b-pascal-Q4_K_M.gguf
for i in $(seq 700); do [[ $(grep -c DL_DONE dl.out) -ge 2 || -e STOPDENSE ]] && break; sleep 3; done
r(){ [[ -e STOPDENSE || ! -f $2 ]] && { echo "skip $1"; return; }; VER=$1 M=$2 EXTRA="$3" bash run_ll.sh; sleep 5; }
r qwen27-q4 $M1 ""; r gemma31-q4 $M2 ""; r qwen27-q4-mtp $M1 "--spec-type draft-mtp --spec-draft-n-max 2"
echo DENSE_DONE
