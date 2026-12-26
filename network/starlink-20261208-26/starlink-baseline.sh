#!/bin/bash
# starlink-baseline: started 2026-12-08 as a 72 h baseline; Dino switched to the Max plan 13 min in (08:15),
# so the log is Max data. Dino wanted at least a WEEK on Max; it stopped at 72 h (12-11 14:00). 12-13: extended, then made permanent.
# Every 15 min: 40 pings to 1.1.1.1 via the house route (Flint -> Starlink) + dish stats (local gRPC, 192.168.100.1:9200).
# At :00 and :30: download (4 x 50 MB, Cloudflare) and upload (4 x 10 MB) speed; ping under load at :00 only.
# 2026-12-13 (Dino): permanent now, feeds the Starlink line on the fleet LCARS wall (fleet-probe reads the last rows).
OUT=$HOME/.logs/starlink-baseline.tsv
[ -s "$OUT" ] || printf "ts\tavg_ms\tmax_ms\tjitter_ms\tloss_pct\tdown_mbps\tup_mbps\tloaded_avg_ms\tdish_pop_ms\tdish_drop\tdish_obstructed_frac\tdish_state\n" > "$OUT"
p=$(ping -4 -q -c 40 -i 0.25 -W 2 1.1.1.1 2>/dev/null | awk -F'[ /,%]+' '/packet loss/{for(i=1;i<=NF;i++) if($i=="packet") l=$(i-1)} /rtt/{a=$8;m=$9;j=$10} END{printf "%s\t%s\t%s\t%s",(a==""?"NA":a),(m==""?"NA":m),(j==""?"NA":j),(l==""?"100":l)}')
d=NA; u=NA; la=NA
m=$((10#$(date +%M)))
if [ $m -lt 15 ] || { [ $m -ge 30 ] && [ $m -lt 45 ]; }; then   # speed every 30 min (12-13: was hourly)
  d=$( ( for i in 1 2 3 4; do curl -4 -s -m 20 -o /dev/null -w '%{http_code} %{speed_download}\n' "https://speed.cloudflare.com/__down?bytes=50000000" & done; wait ) | awk '$1==200{s+=$2} END{printf "%.0f", s*8/1e6}')
  u=$( ( for i in 1 2 3 4; do head -c 10000000 /dev/urandom | curl -4 -s -m 30 -o /dev/null -w '%{http_code} %{speed_upload}\n' --data-binary @- https://speed.cloudflare.com/__up & done; wait ) | awk '$1==200{s+=$2} END{printf "%.0f", s*8/1e6}')
  [ $m -lt 15 ] && la=$( ( ping -4 -q -c 40 -i 0.25 1.1.1.1 | awk -F'[ /]+' '/rtt/{print $8}' ) & ( for i in 1 2 3 4; do curl -4 -s -m 12 -o /dev/null "https://speed.cloudflare.com/__down?bytes=100000000" & done; wait ) >/dev/null; wait )   # ping-under-load stays hourly (400 MB of load each time)
fi
dish=$(cd /tmp && timeout 40 uvx -q --from starlink-grpc-core python -c "
import starlink_grpc as s
c=s.ChannelContext(target='192.168.100.1:9200'); d={}
for x in s.status_data(c):
  d.update(x) if isinstance(x,dict) else None
print('%.1f\t%.3f\t%.4f\t%s'%(d.get('pop_ping_latency_ms') or -1, d.get('pop_ping_drop_rate') or 0, d.get('fraction_obstructed') or 0, d.get('state')))
" 2>/dev/null || printf "NA\tNA\tNA\tNA")
printf "%s\t%s\t%s\t%s\t%s\t%s\n" "$(date '+%F %T')" "$p" "${d:-NA}" "${u:-NA}" "${la:-NA}" "$dish" >> "$OUT"
