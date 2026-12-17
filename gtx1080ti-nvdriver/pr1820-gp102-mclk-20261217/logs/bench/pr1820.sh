#!/bin/bash
# nvdriver #1820 (GP102 MCLK PLL readback) on 2x GTX 1080 Ti. One session, ends on production.
# BAR0 mmap is refused while nvidia_rs is bound (EINVAL), so PLL words are read only between unload and load.
# prod idle -> base1 -> head1 -> base2 -> head2 -> prod idle + prod under load. Reads only; no register writes.
set -u; source ~/candidate-20261214/lib.sh
T=$HOME/test-1820; cd $T
PY=$HOME/torch-venv/bin/python
PRODOPTS=(runtime_engines=1 'pci_target=*' driver_version=580.178.04 gp10x_fan_pmu=1 gp10x_mclk_p0=3 gp10x_boost3=1 gp102_cold_post=1)
DONE=0
trap 'if [ $DONE -ne 1 ]; then echo "[$(ts)] aborted -> restore"; restore_prod; echo "after restore: $(loaded_id)"; fi' EXIT
mark() { echo "MARK $1 $(date "+%F %T")" | tee -a $T/marks.txt; }
clean() {
  local tn=$(cat /proc/sys/kernel/tainted) d=$(ps -eLo stat,comm | awk '$1 ~ /^D/ && $2 ~ /nv_open_q|nvidia/')
  echo "[$(ts)] gate[$1]: tainted=$tn D-state='${d}'"
  if [ $(( tn & ~12288 )) -ne 0 ] || [ -n "$d" ]; then echo "[$(ts)] GATE FAIL at $1 -> stop"; exit 8; fi
}
gpu() {
  local name=$1 to=$2; shift 2; clean "$name"; echo "[$(ts)] >> $name"
  "${L[@]}" timeout -k 5 $to "$@" > $T/$name.out 2>&1; local rc=$?
  grep -vE "$LQ" $T/$name.out | grep -vE '^\s*$' | grep -v '^JSON' | tail -${TAILN:-12}
  echo "[$(ts)] << $name rc=$rc"
  if [ $rc -eq 124 ] || [ $rc -eq 137 ]; then echo "[$(ts)] TIMEOUT/HANG in $name -> stop, restore"; exit 9; fi
  return $rc
}
optsfor() { local ko=$1 tag=$2; /sbin/modinfo -p $ko | cut -d: -f1 > $T/$tag-params.txt; OPTS=()
  for o in "${PRODOPTS[@]}"; do if grep -qx "${o%%=*}" $T/$tag-params.txt; then OPTS+=("$o"); else echo "  $tag: DROP ${o%%=*} (unknown to module)"; fi; done
  echo "  $tag OPTS: ${OPTS[*]}"; }
regs() { clean "regs-$1"; sudo python3 -I $T/pllread.py "$1"; }
smi() { TAILN=40 gpu "smi-$1" 60 nvidia-smi -q -d CLOCK,PERFORMANCE; TAILN=4 gpu "smicsv-$1" 60 nvidia-smi --query-gpu=index,pci.bus_id,pstate,clocks.mem,clocks.gr --format=csv; }
hwn() { local i; for i in $(seq 1 $2); do echo -n "[$(ts)] hw $1#$i "; hw; sleep ${3:-1}; done; }
desc() { local p; for p in $(ps -o pid= --ppid $1 2>/dev/null); do desc $p; echo $p; done; }
dm() { sudo dmesg | tail -n +$1 | grep -iE "xid|oops|bug|warn|taint|fail|error|status=0x" | grep -v "L2 flush" | sort | uniq -c | sort -rn | head -${2:-12}; }

cycle() { # $1 tag  $2 ko  ; loads, reads at idle, triggers runtime via smoke (CUDA expected to fail on master base), reads again
  local tag=$1 ko=$2; mark "$tag-start"; local d0=$(sudo dmesg | wc -l)
  unload || exit 1; clean "post-unload-$tag"; regs "$tag-unbound"
  OPTS=("${MOPTS[@]}"); load_ko $ko || exit 1
  hwn "$tag-pre-open" 2
  gpu "$tag-smoke" 120 $PY $C/smoke.py
  hwn "$tag-after-smoke" 3
  smi "$tag"
  hwn "$tag-idle" 12 1
  gpu "$tag-smoke2" 120 $PY $C/smoke.py
  hwn "$tag-after-smoke2" 3
  echo "[$(ts)] $tag kernel log (problem lines):"; dm $d0
  sudo dmesg | tail -n +$d0 > $T/$tag-dmesg.txt
  mark "$tag-end"
}

sha256sum -c SHA256SUMS || exit 1
optsfor $T/base.ko base; BOPTS=("${OPTS[@]}")
optsfor $T/head.ko head; HOPTS=("${OPTS[@]}")
[ "${BOPTS[*]}" = "${HOPTS[*]}" ] || { echo "param sets differ"; exit 1; }; MOPTS=("${BOPTS[@]}")
~/bin/bench-gpu take claude "nvdriver #1820 GP102 mclk readback: base vs head, read-only" || { DONE=1; exit 1; }
mark take
echo "== prod: $(loaded_id)"; hwn prod-busy 1
sleep 15; hwn prod-idle 3 2; smi prod-idle; hwn prod-idle-after-smi 2

cycle base1 $T/base.ko
cycle head1 $T/head.ko
cycle base2 $T/base.ko
cycle head2 $T/head.ko

echo "== restore production"; mark prod-restore
unload || exit 1; clean post-unload-last; regs unbound-last; load_ko prod || exit 1
echo "prod loaded: $(loaded_id)"
gpu prod-smoke 120 $PY $C/smoke.py
sleep 10; hwn prod-idle2 3 2; smi prod-idle2
echo "== prod load both cards 25 s (thermal guard 84 C)"; clean prod-load
"${L[@]}" timeout -k 5 90 $PY $C/load.py 0 25 > $T/prod-load0.out 2>&1 & P0=$!
"${L[@]}" timeout -k 5 90 $PY $C/load.py 1 25 > $T/prod-load1.out 2>&1 & P1=$!
TRIP=0; sleep 10
for i in 1 2 3 4 5; do l=$(hw); echo "[$(ts)] load t=$((8+i*2)) $l"
  for t in $(echo "$l" | grep -oE 'T=[0-9]+' | cut -d= -f2); do [ "$t" -ge 84 ] && TRIP=1; done
  [ $i -eq 3 ] && "${L[@]}" timeout -k 5 30 nvidia-smi --query-gpu=index,pstate,clocks.mem,clocks.gr --format=csv > $T/smicsv-prod-load.out 2>&1
  if [ $TRIP -eq 1 ]; then echo "THERMAL GUARD"; for p in $P0 $P1; do sudo kill -TERM $(desc $p) 2>/dev/null; done; break; fi
  sleep 1
done
wait $P0; r0=$?; wait $P1; r1=$?; echo "load rc=$r0/$r1 trip=$TRIP"; grep -h card $T/prod-load0.out $T/prod-load1.out; grep -vE "$LQ" $T/smicsv-prod-load.out | tail -3
sleep 8; hwn prod-after-load 2 2
~/bin/bench-gpu free --resume; DONE=1
mark end
echo "== final module: $(loaded_id) tainted=$(cat /proc/sys/kernel/tainted)"
for i in $(seq 1 24); do sleep 10; h=$(curl -s -m 5 http://10.0.0.20:8040/health); [ -n "$h" ] && echo "$h" | grep -q ok && break; done; echo "[$(ts)] health: $h"; mark health
~/bin/bench-gpu status
echo "RUN COMPLETE"
