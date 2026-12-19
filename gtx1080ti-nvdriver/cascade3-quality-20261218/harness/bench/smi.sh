#!/bin/bash
# 1 Hz sampler: timestamp + nvdriver hwmon temps + free RAM, appended to a log (watch temps)
for h in /sys/class/hwmon/hwmon*; do n=$(cat $h/name 2>/dev/null); echo "$h $n"; done > $1.map
while true; do
  line="$(date -Is)"; for h in /sys/class/hwmon/hwmon*; do n=$(cat $h/name 2>/dev/null); [ "$n" = nvdriver ] && line="$line $(basename $h):$(cat $h/temp1_input 2>/dev/null)"; done
  echo "$line $(free -m | awk 'NR==2{print "freeMB="$7}')"; sleep ${2:-20}
done >> $1
