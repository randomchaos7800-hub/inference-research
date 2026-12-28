# on the bench: chk.py VER CHECKDIR : targets, comparison with stock, link and idle summary
import csv,json,glob,sys,collections as C
from statistics import mean
V,T=sys.argv[1:]
def cur(p):
    o=[]
    for x in list(csv.reader(open(p)))[1:]:
        try: o.append((x[0],int(x[1]),int(x[2]),int(x[3]),float(x[4])/1e6,int(x[5]),x[6],x[7]))
        except (ValueError,IndexError): pass
    return o
st=json.load(open("runs/p40-stock/q4-iq4nl/one-mtp.json")); g=lambda d:[x["text"] for x in (d["decode"] if isinstance(d["decode"],list) else d["decode"]["runs"])]
for r in sorted(glob.glob(f"runs/p40-{V}-*")):
    t={}; sp=[]
    for l in open(r+"/q4-iq4nl.log"):
        for k in ("p16k","p32k"):
            if f" {k} " in l and ("PREFILL_START" in l or "PREFILL_DONE" in l): t.setdefault(k,[]).append(l[11:19])
        if "DECODE_DONE" in l or "PREFILL_DONE" in l: sp.append(" ".join(w for w in l.split() if w.startswith(("median","pp=","p4k","p16k","p32k"))))
    a=cur(r+"/gpu.csv"); w=[x for x in a if t["p16k"][0]<=x[0]<=t["p32k"][1] and x[5]>50]; al=[x for x in a if x[5]>50]; j=json.load(open(r+"/q4-iq4nl/one-mtp.json"))
    print(r,sp); print("  n",len(w),"over250",sum(x[4]>250 for x in w),"over265",sum(x[4]>265 for x in w),"peakW",round(max(x[4] for x in w)),"avgW",round(mean(x[4] for x in w)),"mincore",min(x[2] for x in w),"core",sorted(C.Counter(x[2] for x in w).items()),"mem",dict(C.Counter(x[3] for x in al)),"Tmax",max(x[1] for x in al))
    print("  same as stock",sum(x==y for x,y in zip(g(j),g(st)))+sum(j[k]["text"]==st[k]["text"] for k in ("p4k","p16k","p32k")),"of 8, xid:",open(r+"/xid.txt").read()[:200] or "none")
L=[x for x in list(csv.reader(open(T+"/link.csv")))[1:] if len(x)>8]; c=C.Counter((("load" if x[5].isdigit() and int(x[5])>50 else "idle"),x[6],"x"+x[7],x[2],x[3]) for x in L)
for k,v in sorted(c.items()): print(v,k)
low=[x for x in L if x[3]!="3615" and x[4].isdigit()]; hi=[i for i,x in enumerate(L) if x[3]=="3615"]
def show(n,s): print(n,"n",len(s),"W avg",round(mean(int(x[4])/1e6 for x in s),1) if s else None,"min/max",(round(min(int(x[4]) for x in s)/1e6,1),round(max(int(x[4]) for x in s)/1e6,1)) if s else None,"temp",(s[0][1],s[-1][1]) if s else None,"clocks",dict(C.Counter((x[2],x[3]) for x in s)))
if hi: show("empty idle BEFORE",[x for x in L[:hi[0]] if x in low]); show("empty idle AFTER",[x for x in L[hi[-1]+1:] if x in low])
