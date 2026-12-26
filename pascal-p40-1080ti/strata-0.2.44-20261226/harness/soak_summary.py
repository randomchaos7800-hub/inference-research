import json,statistics as S,sys
d=json.load(open(sys.argv[1])); R=d["runs"]; M=d["mon"]; t0=M[0]["t"]
c=[r for r in R if r["name"]=="chat"]
def v(m,g,i): return [int(x[g][i]) for x in m if x[g][i] is not None]
print("| Minutes | Chat runs | Median tok/s | Slowest | Card 0 mean C | Max C | Median MHz | Mean W | Card 1 busy % | RAM free MiB (min) |\n|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|")
for b in range(0,65,5):
    s=lambda t:b*60<=t<(b+5)*60
    a=[r["tg_tps"] for r in c if s(r["at"])]; m=[x for x in M if s(x["t"]-t0)]
    T=v(m,"g0",2); u=v(m,"g1",5)
    print(f"| {b}-{b+5} | {len(a)} | {S.median(a):.1f} | {min(a):.1f} | {S.mean(T)/1000:.0f} | {max(T)//1000} | {S.median(v(m,'g0',3)):.0f} | {S.mean(v(m,'g0',6))/1e6:.0f} | {100*sum(x>5 for x in u)/len(u):.0f} | {min(r['avail_mib'] for r in R if s(r['at']))} |")
print("missing sensor samples:",sum(any(y is None for y in x["g0"]) for x in M),"of",len(M))
slow=[(r["k"],r["at"],r["tg_tps"]) for r in c if r["tg_tps"]<35]; print("chat under 35 tok/s:",len(slow),slow[:25])
