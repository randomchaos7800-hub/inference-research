#!/bin/bash
# Usage: sample-rapl.sh CSV PIDFILE
set -u
csv=$1
pidfile=$2
export LC_ALL=C
exec sudo bash -c "echo \$\$ > '$pidfile'; while true; do printf '%s %s\n' \"\$(date +%s.%N)\" \"\$(cat /sys/class/powercap/intel-rapl:0/energy_uj)\"; sleep 1; done" > "$csv"
