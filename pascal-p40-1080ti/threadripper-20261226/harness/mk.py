import re
A='"--gpu-node", "0=/dev/nvidia-rs-rmapi-gpu0", "--bdf", "0=0000:01:00.0",'
B='"--gpu-node", "2=/dev/nvidia-rs-rmapi-gpu2", "--bdf", "2=0000:41:00.0",'
def sub(t,a,b,n=1):
    assert t.count(a)==n,(a,t.count(a)); return t.replace(a,b)
q=open('../w0/q4_bench.py').read(); q=sub(q,A,B); q=sub(q,'((2, "g0"), (3, "g1"))','((3, "g0"), (1, "g1"))'); open('q4_bench_tr.py','w').write(q)
n=open('../w0/nemo_bench.py').read(); n=sub(n,A,B); n=sub(n,'enumerate((2, 3))','enumerate((3, 1))'); open('nemo_bench_tr.py','w').write(n)
g=open('../w0/glimmer_bench.py').read(); g=sub(g,A,B); g=sub(g,'"--gpu-node", "1=/dev/nvidia-rs-rmapi-gpu1", "--bdf", "1=0000:02:00.0"','"--two-cards-not-set-up-here"')
g=sub(g,'hwmon2/temp1_input','hwmonS/temp1_input'); g=sub(g,'hwmon3/temp1_input','hwmon1/temp1_input'); g=sub(g,'hwmonS','hwmon3'); open('glimmer_bench_tr.py','w').write(g)
r=open('remote.txt').read(); r=r[r.index('#!/bin/bash'):]
r=sub(r,'on card 0, production up on card 1','on the SPARE card (Threadripper, 41:00.0, rmapi gpu2), production up on 0a:00.0. The P40 (0b:00.0) is never opened')
r=sub(r,'runs/1080ti-gen3','runs/1080ti-tr'); r=sub(r,'TAG="card 0: home3 strata baselines"','TAG="spare 41:00.0: home3 strata baselines"')
r=sub(r,'exec 9>$HOME/engines/card0.flock; flock -n 9 || { echo "card0 locked by another job"; exit 1; }',
'''exec 9>$HOME/engines/gpu2.flock; flock -n 9 || { echo "spare card locked by another job"; exit 1; }
exec 8>$HOME/engines/card0.flock; flock -n 8 || { echo "old card0 lock is held"; exit 1; }''')
r=r.replace('9>&-','8>&- 9>&-')
r=sub(r,'q(){ nvidia-smi -i 0 --query-gpu=$1 --format=csv,noheader,nounits; }',
'''S=/sys/bus/pci/devices/0000:41:00.0; P=/sys/bus/pci/devices/0000:0a:00.0; T4=/sys/bus/pci/devices/0000:0b:00.0
[[ $(readlink -f /sys/class/hwmon/hwmon3/device) = $(readlink -f $S) && $(readlink -f /sys/class/hwmon/hwmon1/device) = $(readlink -f $P) ]] || { echo "sensor numbers moved"; exit 1; }
# nvidia-smi only through the launcher, with only the spare visible
q(){ sudo -n python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 2=/dev/nvidia-rs-rmapi-gpu2 --bdf 2=0000:41:00.0 --user 1000:1000 -- timeout 30 nvidia-smi --query-gpu=$1 --format=csv,noheader,nounits 8>&- 9>&-; }
h(){ cat $1/hwmon/hwmon*/$2 2>/dev/null; }
temp(){ local t; t=$(h $S temp1_input); [[ "$t" =~ ^[0-9]+$ ]] && echo $((t/1000)) || echo NA; }
p40(){ [[ -z "$(h $T4 temp1_input)" ]] && echo closed || echo OPEN; }''')
r=sub(r,'00000000:01:00.0 ]] || { echo "card 0 is not','00000000:41:00.0 ]] || { echo "that is not')
r=r.replace('card 0 busy','spare busy').replace('card0 MiB after','spare MiB after')
a=r.index('nvidia-smi --query-gpu=timestamp'); b=r.index('& SM=$!')
r=r[:a]+'''[[ $(p40) = closed ]] || { echo "P40 looks open, not starting"; exit 1; }
( exec 8>&- 9>&-; echo "time,spare_temp,spare_gpc,spare_mem,spare_uW,spare_util,spare_link,spare_width,prod_temp,prod_util,prod_link,p40"
  while :; do echo "$(date +%T),$(temp),$(h $S gpc_clock_mhz),$(h $S mem_clock_mhz),$(h $S power1_average),$(h $S gpu_util_pct),$(cat $S/current_link_speed),$(cat $S/current_link_width),$(h $P temp1_input),$(h $P gpu_util_pct),$(cat $P/current_link_speed),$(p40)"; sleep 2; done ) > $O/gpu.csv '''+r[b:]
r=sub(r,'st=0; while sleep 2; do g=$(q temperature.gpu);','''st=0; blind=0; while sleep 2; do g=$(temp)
  if [[ $g = NA ]]; then g=0; [[ -n "$(ours)" ]] && blind=$((blind+1)) || blind=0; else blind=0; fi
  if [[ $blind -ge 30 ]]; then p=$(ours); kill -TERM $p; blind=0; echo "$(date -Is) NO TEMPERATURE for 60 s, stopped our engine" >> $R; fi
  if [[ $(p40) = OPEN ]]; then touch STOP q4/STOP; p=$(ours); [[ -n "$p" ]] && kill -TERM $p; echo "$(date -Is) P40 OPENED, stopping" >> $R; sleep 60; fi
 ''')
r=sub(r,'for i in $(seq 20); do [[ $(q temperature.gpu) -le 62 ]] && break; sleep 3; done','for i in $(seq 20); do t=$(temp); [[ $t = NA || $t -le 62 ]] && break; sleep 3; done')
r=sub(r,'temp=$(q temperature.gpu) mem','temp=$(temp) p40=$(p40) mem')
for x in ('q4','nemo','glimmer'): r=r.replace(x+'_bench.py',x+'_bench_tr.py')
open('run_tr.sh','w').write(r)
