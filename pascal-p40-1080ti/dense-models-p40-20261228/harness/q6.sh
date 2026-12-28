#!/bin/bash
# downloads the Q6_K, then runs it on the P40 plain and with its MTP layer, same settings as the Q4 runs. CPU and disk logged during the runs
cd ~/work/nemotron120; export LL=$HOME/llama.cpp-p40/build; M=$HOME/models/dense-p40/qwen38_27b-pascal-Q6_K.gguf
bash dl.sh ~/models/dense-p40 Beer-Gut-Boomer/Qwen3.8-27B-Pascal-GP102-GGUF qwen38_27b-pascal-Q6_K.gguf f0542338afc5c06f > dlq6.out 2>&1
[[ -f $M ]] || { echo "no file"; cat dlq6.out; echo Q6_DONE; exit 1; }
for i in $(seq 60); do pgrep -x "rustc|cargo|rsync" >/dev/null || break; sleep 5; done
( while :; do echo "## $(date +%T) $(awk '$3=="nvme0n1"{print "rd",$6}' /proc/diskstats)"; top -b -d 0.9 -n 2 -w 150 | awk '/^top/{b++} b==2&&$1+0>0&&$9+0>8{print $9,$12}' | head -6; done ) > cpu-q6.txt & L=$!
trap 'kill $L; echo Q6_DONE' EXIT
VER=qwen27-q6 M=$M bash run_ll.sh; sleep 5
VER=qwen27-q6-mtp M=$M EXTRA="--spec-type draft-mtp --spec-draft-n-max 2" bash run_ll.sh
