#!/bin/bash
# Usage: sample-hwmon.sh HWMON_NAME CSV
# Reads temp1_input (millidegree C) and pwm1 once a second.
set -u
want=$1
csv=$2
find_hwmon() {
  local d n
  for d in /sys/class/hwmon/hwmon*; do
    n=$(cat "$d/name" 2>/dev/null || true)
    if [[ "$n" == "$want" ]]; then
      echo "$d"
      return 0
    fi
  done
  return 1
}
h=$(find_hwmon || true)
if [[ -z "$h" ]]; then
  echo "no hwmon named $want" >&2
  exit 0
fi
echo "hwmon=$h name=$want" >&2
while true; do
  if [[ ! -r "$h/temp1_input" ]]; then
    h=$(find_hwmon || true)
    if [[ -z "$h" ]]; then
      echo "hwmon $want disappeared" >&2
      exit 0
    fi
  fi
  t=$(cat "$h/temp1_input" 2>/dev/null || echo "")
  p=$(cat "$h/pwm1" 2>/dev/null || echo "")
  printf '%s,%s,%s\n' "$(date +%s.%N)" "$t" "$p"
  sleep 1
done > "$csv"
