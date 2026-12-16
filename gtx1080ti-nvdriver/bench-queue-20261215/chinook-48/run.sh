#!/bin/bash
# Test 3: Chinook v0.14.0 + #48 (682c2ff) two-card OOM retest, Qwen4-35B-A3B UD-IQ4_NL, flags as the 12-08 v0.8.1 run.
# Configs: default (prompt chunk 8192 = v0.14.0 behaviour), --fnfl-prompt-chunk 4096, --fnfl-prompt-chunk 2048.
set -u
R=~/engines/bench-queue-1215/chinook; mkdir -p $R/logs
X=~/engines/chinook-0140p48/build-sm61/bin
M=/home/dino/llama/models/qwen4/UD-IQ4_NL/Qwen4-35B-A3B-UD-IQ4_NL-00001-of-00002.gguf
ENVL="LD_LIBRARY_PATH=$X:$HOME/engines/ucx-prefix/lib:$HOME/cuda-12.9/targets/x86_64-linux/lib:$HOME/cuda-12.9/lib64 CHINOOK_HOST_RESERVE_MIB=1024"
LCH="sudo python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 0=0000:01:00.0 --bdf 1=0000:02:00.0 --user 1000:1000 --"
ts() { date +%H:%M:%S; }
alive() { ps -eo comm | awk -v c=$1 '$1==c{f=1} END{exit !f}'; }
pids() { ps -eo pid,comm | awk -v c=$1 '$2==c{print $1}'; }
state_dump() {
  { echo "== $(date) state in $1"; ps -eo pid,stat,etime,comm,args | awk '$4 ~ /llama|python|nvidia/'
    lsmod | awk '$1 ~ /nvidia/'; sudo dmesg | tail -40; free -g; } >> $R/logs/wedge-state.log 2>&1
}
stopsrv() {
  sudo kill -INT $(pids llama-server) 2>/dev/null
  for i in $(seq 1 20); do alive llama-server || return 0; sleep 2; done
  state_dump "server shutdown"; sudo kill -9 $(pids llama-server) 2>/dev/null; sleep 5; alive llama-server && echo SERVER-WONT-DIE
}
run() {   # tag extra-args...
  local tag=$1; shift; local S=$R/logs/$tag.summary; : > $S
  echo "##### $(ts) $tag :: llama-server -c 32768 -np 1 -t 7 $*" | tee -a $S
  local D0=$(sudo dmesg | wc -l)
  $LCH nvidia-smi --query-gpu=index,memory.used,temperature.gpu,power.draw --format=csv,noheader,nounits -lms 500 > $R/logs/smi-$tag.log 2>&1 &
  ( while alive nvidia-smi || [ ! -e $R/logs/stop-$tag ]; do   # temperature + host-RAM guards
      [ -e $R/logs/stop-$tag ] && break
      t=$(tail -n 2 $R/logs/smi-$tag.log | awk -F', ' '{if($3+0>m)m=$3+0}END{print m+0}')
      a=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
      if [ "$t" -ge 83 ] || [ "$a" -lt 1200 ]; then echo "GUARD: temp $t C / MemAvailable $a MB -> killing server" >> $S; sudo kill -TERM $(pids llama-server); fi
      sleep 2; done ) &
  rm -f $R/logs/stop-$tag
  $LCH env $ENVL $X/llama-server -m $M --host 127.0.0.1 --port 8099 --no-webui -c 32768 -np 1 -t 7 "$@" > $R/logs/srv-$tag.log 2>&1 &
  local ok=0 i
  for i in $(seq 1 60); do sleep 3; curl -s -m 3 127.0.0.1:8099/health | grep -q ok && { ok=1; break; }; alive llama-server || [ $i -lt 3 ] || break; done
  if [ $ok = 1 ]; then
    echo "healthy after ~$((i*3))s" | tee -a $S
    grep -aE "CHINOOK_PLAN|prompt.chunk|PB1|PF1|MU1 ledger|free [0-9.]+ */|expert pool|slots|graphs" $R/logs/srv-$tag.log | grep -v "selected slot" | cut -c1-600 | head -14 | tee -a $S
    timeout 900 python3 $R/client.py short 3 128 | tee -a $S
    timeout 900 python3 $R/client.py long 3 64 | tee -a $S
    timeout 1200 python3 $R/client.py xl 2 64 | tee -a $S
    [ ${PIPESTATUS[0]} = 124 ] && state_dump "$tag client"
  else
    echo "LOAD FAILED / not healthy" | tee -a $S
    grep -aE "CHINOOK_PLAN|rror|out of memory|OOM|refus|cudaMalloc" $R/logs/srv-$tag.log | cut -c1-600 | head -12 | tee -a $S
  fi
  echo "log errors: error_word=$(grep -a -c 'error word' $R/logs/srv-$tag.log) err_all_nan=$(grep -a -c err_all_nan $R/logs/srv-$tag.log) oom=$(grep -a -ci 'out of memory' $R/logs/srv-$tag.log)" | tee -a $S
  stopsrv | tee -a $S
  touch $R/logs/stop-$tag; sudo kill -INT $(pids nvidia-smi) 2>/dev/null; sleep 2
  awk -F', ' 'NF>=4{c=$1; if($2>v[c])v[c]=$2; if($3>t[c])t[c]=$3}END{for(c in v)printf "GPU%s: peak VRAM %d MiB, max temp %d C\n",c,v[c],t[c]}' $R/logs/smi-$tag.log | sort | tee -a $S
  sudo dmesg | tail -n +$((D0+1)) | grep -vE "bringup note|rt UVM|rt RM_CONTROL|DMA mask" | head -6 | tee -a $S
  echo "##### END $tag $(ts)" | tee -a $S
}
bench-gpu take claude "test3 chinook v0.14.0 prompt-chunk" || exit 1
trap 'stopsrv; bench-gpu free --resume' EXIT
echo "== $(ts) start $(git -C ~/engines/chinook-0140p48 log -1 --format=%h)"; free -g | sed -n 2p
run c14-default
run c14-chunk4096 --fnfl-prompt-chunk 4096
run c14-chunk2048 --fnfl-prompt-chunk 2048
echo "== $(ts) done"
