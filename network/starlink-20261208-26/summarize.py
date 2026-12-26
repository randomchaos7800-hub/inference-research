# Summary of starlink-baseline.tsv (Starlink Max plan, 2026-12-08 08:15 to 2026-12-26 08:30 PT).
import csv, statistics as st, sys
rows=[r for r in csv.DictReader(open(sys.argv[1] if len(sys.argv)>1 else 'starlink-baseline.tsv'),delimiter='\t') if r['ts']>='2026-12-08 08:15']
def col(k): 
    out=[]
    for r in rows:
        try: out.append(float(r[k]))
        except (ValueError, TypeError): pass
    return out
def pct(a,p): a=sorted(a); return a[min(len(a)-1,int(round(p/100*(len(a)-1))))]
ping=col('avg_ms'); loss=col('loss_pct'); dn=col('down_mbps'); up=col('up_mbps'); la=col('loaded_avg_ms')
print(f"checks {len(rows)}  first {rows[0]['ts']}  last {rows[-1]['ts']}")
print(f"ping ms: median {st.median(ping):.1f}  p95 {pct(ping,95):.1f}  p99 {pct(ping,99):.1f}")
print(f"ping under load ms: median {st.median(la):.1f}  p95 {pct(la,95):.1f}  (n {len(la)})")
print(f"loss: checks with any loss {sum(x>0 for x in loss)}/{len(loss)}, mean {st.mean(loss):.2f}%, checks at 100% loss {sum(x>=100 for x in loss)}")
print(f"download Mbps: median {st.median(dn):.0f}  p10 {pct(dn,10):.0f}  p90 {pct(dn,90):.0f}  max {max(dn):.0f}  share >=100: {100*sum(x>=100 for x in dn)/len(dn):.1f}%  (n {len(dn)})")
print(f"upload Mbps: median {st.median(up):.0f}  (n {len(up)})")
print("dish states:", {s: sum(r['dish_state']==s for r in rows) for s in set(r['dish_state'] for r in rows)})
