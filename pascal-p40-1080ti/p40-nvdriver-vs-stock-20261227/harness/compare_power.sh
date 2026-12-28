cd ~/engines/strata-w0; O=$(ls -dt runs/p40-$1-* | head -1); for i in $(seq 95); do grep -q FINISHED $O/results.txt && break; sleep 1; done
python3 - $O <<"PY"
import sys,json,csv,datetime,glob,os
def cur(p):
    r=[x for x in csv.reader(open(p+"/gpu.csv"))][1:]; o=[]
    for x in r:
        x=[y.strip() for y in x]
        try:
            if "/" in x[0]: o.append((x[0].split()[1][:8],int(x[1]),int(x[2]),float(x[4]),int(x[5])))
            else: o.append((x[0],int(x[1]),int(x[2]),float(x[4])/1e6,int(x[5])))
        except ValueError: pass
    return o
def win(p):
    t={}
    for l in open(p+"/q4-iq4nl.log"):
        for k in ("p16k","p32k"):
            if f" {k} " in l and ("PREFILL_START" in l or "PREFILL_DONE" in l): t.setdefault(k,[]).append(l[11:19])
    return t["p16k"][0],t["p32k"][1]
for p in (sys.argv[1],glob.glob("runs/p40-v34-*")[0],"runs/p40-stock"):
    a,b=win(p); r=[x for x in cur(p) if a<=x[0]<=b and x[4]>50]; c=sorted(x[2] for x in r); w=[x[3] for x in r]
    print(os.path.basename(p),"16K+32K samples",len(r),"dips",sum(x<1531 for x in c),"lowest",c[:8],"avg core",round(sum(c)/len(c)),"W avg",round(sum(w)/len(w)),"max",round(max(w)),"over 250:",sum(x>250 for x in w),"over 260:",sum(x>260 for x in w),"Tmax",max(x[1] for x in r))
a,b=[json.load(open(x+"/q4-iq4nl/one-mtp.json")) for x in (sys.argv[1],"runs/p40-stock")]
g=lambda d:[x["text"] for x in (d["decode"] if isinstance(d["decode"],list) else d["decode"]["runs"])]
print("same as stock",[x==y for x,y in zip(g(a),g(b))]+[a[k]["text"]==b[k]["text"] for k in ("p4k","p16k","p32k")])
PY
grep -hE "PREFILL_DONE" $O/q4-iq4nl.log | cut -c12-80; cat $O/xid.txt; tail -1 $O/results.txt; head -3 ~/GPU_OWNER; sed -n 4p $O/env.txt
