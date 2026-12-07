#!/bin/bash
# swap nvdriver -> stock (unlifted, lifted) -> nvdriver; same llama build for all three
set -u
L=~/q4logs/memclk-1206; mkdir -p $L; exec >>$L/run.log 2>&1
B=~/llama.cpp-src/build/bin
export LD_LIBRARY_PATH=$B:$HOME/cuda-12.9/targets/x86_64-linux/lib:$HOME/cuda-12.9/lib64:$HOME/llama/libs
MD=~/llama/models/qwen4/UD-IQ4_NL/Qwen4-35B-A3B-UD-IQ4_NL-00001-of-00002.gguf
MTP=~/llama/models/qwen4/MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf
COM="-m $MD -ngl 99 -fa on -ctk q8_0 -ctv q8_0 -t 7 --host 127.0.0.1 --port 8099 --parallel 1 --no-webui"
declare -A CFG=([A]="-c 32768 --n-cpu-moe 24" [B]="-c 131072 --n-cpu-moe 28" [C]="-c 32768 --n-cpu-moe 30 -md $MTP --spec-type draft-mtp --spec-draft-n-max 2")
STK=/usr/lib/modules/7.3.6-2-default/extra/nvidia-stock
stopsrv(){ sudo pkill -INT -f "[b]in/llama-server"; for i in $(seq 60); do pgrep -f "[b]in/llama-server" >/dev/null || return 0; sleep 2; done; sudo pkill -KILL -f "[b]in/llama-server"; sleep 3; }
runcfg(){ # state cfg prefix...
  st=$1; c=$2; shift 2; echo "##### ${st}_$c :: ${CFG[$c]}  $(date +%T)"
  nohup "$@" $B/llama-server $COM ${CFG[$c]} > $L/srv_${st}_$c.log 2>&1 &
  ok=0; for i in $(seq 150); do curl -s localhost:8099/health | grep -q ok && { ok=1; break; }; sleep 3; done
  [ $ok = 1 ] || { echo "SERVER FAILED $st $c"; tail -5 $L/srv_${st}_$c.log; stopsrv; return 1; }
  if [ $st != rs ]; then nvidia-smi --query-gpu=clocks.sm,clocks.mem,power.draw,temperature.gpu,pstate --format=csv,noheader,nounits -lms 500 > $L/smi_${st}_$c.log & SP=$!; fi
  python3 ~/cli.py short 128 3; python3 ~/cli.py long 64 3
  if [ $st != rs ]; then kill $SP; awk -F', ' '{sm+=$1;m+=$2;p+=$3;if($4>t)t=$4;n++}END{printf "SMI: avg sm %.0f mem %.0f pwr %.1f maxT %d n %d pstates:",sm/n,m/n,p/n,t,n}' $L/smi_${st}_$c.log; cut -d, -f5 $L/smi_${st}_$c.log | sort | uniq -c | tr '\n' ' '; echo; fi
  stopsrv
}
echo "=== start $(date)"
bench-gpu take claude memclk-stock-vs-nvdriver
RS="sudo env LD_LIBRARY_PATH=$LD_LIBRARY_PATH python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --"
for c in A B C; do runcfg rs $c $RS; done
echo "=== swap to stock $(date +%T)"
sudo /usr/local/sbin/nvdriver-bind-dev-nodes --unbind
echo 0000:01:00.0 | sudo tee /sys/bus/pci/drivers/nvidia_rs/unbind >/dev/null
sudo rmmod nvidia_rs || { echo RMMOD FAIL; exit 1; }
sudo insmod $STK/nvidia.ko && sudo insmod $STK/nvidia-uvm.ko || { echo STOCK INSMOD FAIL; }
sudo nvidia-smi -pm 1; nvidia-smi --query-gpu=driver_version,clocks.mem --format=csv
[ -e /dev/nvidia-uvm ] || { M=$(awk '$2=="nvidia-uvm"{print $1}' /proc/devices); sudo mknod -m 666 /dev/nvidia-uvm c $M 0; sudo mknod -m 666 /dev/nvidia-uvm-tools c $M 1; }
ls -l /dev/nvidia*
for c in A B C; do runcfg stock $c; done
echo "=== lift memory offset $(date +%T)"
sudo python3 ~/nvoffset.py set 1000
for c in A B C; do runcfg lifted $c; done
sudo python3 ~/nvoffset.py set 0
echo "=== restore nvdriver $(date +%T)"
sudo nvidia-smi -pm 0
sudo rm -f /dev/nvidia-uvm /dev/nvidia-uvm-tools
sudo rmmod nvidia_uvm; sudo rmmod nvidia || echo "STOCK RMMOD FAIL"
sudo rm -f /dev/nvidia0 /dev/nvidiactl
sudo modprobe nvidia_rs && sleep 3 && sudo /usr/local/sbin/nvdriver-bind-dev-nodes
lsmod | grep -E "^nvidia"; for h in /sys/class/hwmon/hwmon*; do [ "$(cat $h/name)" = nvdriver ] && echo "hwmon mem $(cat $h/mem_clock_mhz 2>/dev/null)"; done
bench-gpu free
echo "=== done $(date)"
