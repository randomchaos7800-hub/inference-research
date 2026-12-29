import sys,json,re
def load(d,t):
    j=json.load(open(f"{d}/nemo/{t}.json")); c=j["chat5"]; c=json.loads(c) if isinstance(c,str) else c
    L=open(f"{d}/nemo/{t}.engine.log",errors="replace").read().splitlines()
    st=[l for l in L if "state: out=12 pos=38" in l]
    acc=[l for l in L if "spec window:" in l and "source=plain" not in l]
    return c[0],st,acc,[l for l in L if re.search(r"spec: pred|SPEC_CPU|CPU experts",l)]
def ids(c): return next((v for k,v in c.items() if isinstance(v,list) and len(v)>50 and isinstance(v[0],int)),None)
def first(a,b): return next((i for i,(x,y) in enumerate(zip(a,b)) if x!=y),None)
R=[(a.split(":")+[""])[:2] for a in sys.argv[1:]]
X={f"{d}:{t}":load(d,t) for d,t in R}
for k,(c,s,a,i) in X.items(): print(k.split("/")[-1],"keys",[q for q in c if q!="text"][:12],"state",len(s),"ids",len(ids(c) or []),a,i)
K=list(X)
for i in range(len(K)):
  for j in range(i+1,len(K)):
    A,B=X[K[i]],X[K[j]]; h=lambda s:{re.sub(r" hash=.*","",l):l.split("hash=")[1] for l in s}
    a,b=h(A[1]),h(B[1]); d=[k for k in a if a[k]!=b.get(k)]
    ia,ib=ids(A[0]),ids(B[0]); f=first(ia,ib) if ia and ib else "noids"
    print(K[i].split("/")[-1],"vs",K[j].split("/")[-1],"| state differs",len(d),"of",len(a),"first",d[:1],"| first token diff",f,"| text equal",A[0].get("text")==B[0].get("text"))
