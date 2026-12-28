#!/bin/bash
# waits for the Cascade 3 file, then runs it on the P40 with the coding questions, then the same on Lightning 30B
cd ~/work/nemotron120; export LL=$HOME/llama.cpp-p40/build CODE=$HOME/work/nemotron120/code_q.json
M=$HOME/models/cascade3-pascal/cascade-3-30b-a3b-PF-imatrix-only-Q4_1.gguf
for i in $(seq 700); do grep -q DL_DONE dlc3.out && break; sleep 3; done; [[ -f $M ]] || { cat dlc3.out; echo C3_DONE; exit 1; }
( while :; do echo "## $(date +%T) $(awk '$3=="nvme0n1"{print "rd",$6}' /proc/diskstats)"; top -b -d 0.9 -n 2 -w 150 | awk '/^top/{b++} b==2&&$1+0>0&&$9+0>8{print $9,$12}' | head -6; done ) > cpu-c3.txt & L=$!
trap 'kill $L; echo C3_DONE' EXIT
VER=cascade3-q4_1 M=$M bash run_ll.sh; sleep 5
VER=n30-code M=$HOME/models/tom-nemotron35-lightning/nemotron-3.5-lightning-30b-a3b-PF-Q4_1.gguf bash run_ll.sh
