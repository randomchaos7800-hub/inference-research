#!/bin/bash
# on the bench: 60 s of the empty P40, sysfs only, opens nothing. usage: idle.sh NAME
O=$HOME/work/p40-kit/idle-$1-$(date +%H%M).csv; S=/sys/bus/pci/devices/0000:0b:00.0; H=$(echo $S/hwmon/hwmon*); r(){ cat $H/$1 2>/dev/null; }
echo time,temp,core,mem,uW,mV,util,link,width > $O
for i in $(seq 60); do echo "$(date +%T),$(r temp1_input),$(r gpc_clock_mhz),$(r mem_clock_mhz),$(r power1_average),$(r in0_input),$(r gpu_util_pct),$(cat $S/current_link_speed),$(cat $S/current_link_width)" >> $O; sleep 1; done
od -An -tx1 /sys/module/nvidia_rs/notes/.note.gnu.build-id | tr -d " \n" | tail -c 40; echo; readelf -n /lib/modules/$(uname -r)/updates/nvdriver/nvidia_rs.ko | grep -o "Build ID.*"; sha256sum /lib/modules/$(uname -r)/updates/nvdriver/nvidia_rs.ko | cut -c1-8
awk -F, 'NR>1{n++;s+=$5;v+=$6;if(!a||$5<a)a=$5;if($5>b)b=$5;c[$3"/"$4" MHz, "$6" mV, "$8" x"$9", util "$7]++;if(n==1)t=$2;u=$2}END{print n,"readings, avg W",s/n/1e6,"min",a/1e6,"max",b/1e6,"temp",t/1000,"to",u/1000;for(k in c)print c[k],k}' $O; echo $O
