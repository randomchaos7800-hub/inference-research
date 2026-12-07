#!/bin/bash
# usage: run.sh TAG  -> 60s idle, 300s burn, 120s cooldown; samples hwmon every 10s
TAG=$1; OUT=~/nvdriver-logs/airflow/$TAG.csv
H=$(grep -l nvdriver /sys/class/hwmon/hwmon*/name | head -1 | xargs dirname)
samp(){ C=$(grep -l coretemp /sys/class/hwmon/hwmon*/name | head -1 | xargs dirname); N=$(grep -l nct6798 /sys/class/hwmon/hwmon*/name | head -1 | xargs dirname); echo "$(date +%s),$1,$(cat $H/temp1_input),$(cat $H/pwm1),$(cat $H/gpc_clock_mhz),$(cat $H/mem_clock_mhz),$(cat $H/power1_average 2>/dev/null),$(cat $C/temp1_input),$(cat $N/fan1_input),$(cat $N/fan2_input)" >> $OUT; }
echo "ts,phase,gpu_mC,pwm,gpc_mhz,mem_mhz,power_uW,cpu_mC,fan1_rpm,fan2_rpm" > $OUT
for i in $(seq 6); do samp idle; sleep 10; done
sudo python3 ~/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --user 1000:1000 -- ~/torch-venv/bin/python ~/nvdriver-logs/airflow/burn.py 300 > ~/nvdriver-logs/airflow/$TAG.burn.log 2>&1 &
BP=$!; sleep 5
while kill -0 $BP 2>/dev/null; do samp burn; sleep 10; done
for i in $(seq 12); do samp cool; sleep 10; done
echo done >> ~/nvdriver-logs/airflow/$TAG.burn.log
