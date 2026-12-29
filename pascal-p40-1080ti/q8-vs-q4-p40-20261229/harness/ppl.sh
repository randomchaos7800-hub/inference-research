#!/bin/bash
# perplexity of one file: ppl.sh NODE BDF MODEL CHUNKS OUT TIMEOUT_S [extra flags]. Stopped by its own name: a user cannot signal the sudo above it.
N=$1 B=$2 M=$3 C=$4 O=$5 T=$6; shift 6; LL=$HOME/llama.cpp-p40/build; CL=$(dirname $(find $HOME /usr/local /opt -maxdepth 6 -name libcudart.so.12 2>/dev/null | head -1))
RX="^$LL/bin/llama-perplexity -m"
( for i in $(seq $T); do sleep 1; t=$(cat /sys/bus/pci/devices/$B/hwmon/hwmon*/temp1_input); [[ $t -ge 80000 ]] && { echo "TOO HOT $t" >> $O; break; }; done; pkill -TERM -f "$RX"; sleep 5; pkill -KILL -f "$RX" ) & W=$!
sudo -n python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node $N=/dev/nvidia-rs-rmapi-gpu$N --bdf $N=$B --user 1000:1000 -- env -u GGML_CUDA_P2P LD_LIBRARY_PATH=$LL/bin:$CL nice -n 10 $LL/bin/llama-perplexity -m $M -f $HOME/work/q8q4/wiki/wiki.test.raw -c 512 -b 2048 -ub 512 --chunks $C -ngl 99 -fa on -t 8 "$@" > $O 2>&1; r=$?
kill $W 2>/dev/null; exit $r
