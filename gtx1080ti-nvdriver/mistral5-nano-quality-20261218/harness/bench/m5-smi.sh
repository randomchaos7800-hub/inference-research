#!/bin/bash
# m5-smi.sh start|stop : nvidia-smi sampler (index, MiB, W, C) at 0.5 s in the namespace launcher -> ~/engines/logs/smi_cur.log (read by lmxtail.sh)
LOGD=$HOME/engines/logs; mkdir -p $LOGD
case "$1" in
start) nohup setsid sudo python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 0=0000:01:00.0 --bdf 1=0000:02:00.0 --user 1000:1000 -- nvidia-smi --query-gpu=index,memory.used,power.draw,temperature.gpu --format=csv,noheader,nounits -lms 500 > $LOGD/smi_m5.log 2>&1 < /dev/null &
  sleep 3; ln -sf $LOGD/smi_m5.log $LOGD/smi_cur.log; tail -2 $LOGD/smi_m5.log;;
stop) sudo pkill -x nvidia-smi; echo stopped;;
esac
