"""parity.py teach DIR | parity.py cmp REFDIR DIR : KL divergence and top-1 agreement from 'ncx golden' files (top 64 + the rest as one bucket)"""
import sys,os,glob,json,numpy as np
def rd(f):
    b=np.fromfile(f,dtype=np.int32); n=int(b[0]); r=b[1:].reshape(n,193); fl=r.view(np.float32)
    return n,fl[:,0].astype(np.float64),r[:,1:65],fl[:,65:129].astype(np.float64),fl[:,129:193].astype(np.float64)
if sys.argv[1]=="teach":
    d=sys.argv[2]; P={x["id"]:x["ids"] for x in json.load(open(sys.argv[3]))}
    for f in glob.glob(d+"/*.bin"):
        if f.endswith(".tids.bin"): continue
        i=os.path.basename(f)[:-4]; n,_,t,_,_=rd(f)
        with open(f"{d}/{i}.tids.bin","wb") as o: np.array([n]+P[i],dtype=np.int32).tofile(o); t.astype(np.int32).tofile(o)
else:
    K=[];A=[];G=[];D=[]
    for f in sorted(glob.glob(sys.argv[2]+"/*.tids.bin")):
        i=os.path.basename(f)[:-9]; n,l,t,v,_=rd(f"{sys.argv[2]}/{i}.bin"); m,l2,t2,_,a=rd(f"{sys.argv[3]}/{i}.bin"); assert n==m
        lp=v-l[:,None]; lq=a-l2[:,None]; p=np.exp(lp); q=np.exp(lq); rp=np.clip(1-p.sum(1),1e-9,1); rq=np.clip(1-q.sum(1),1e-9,1)
        K.append((p*(lp-lq)).sum(1)+rp*np.log(rp/rq)); A.append(t[:,0]==t2[:,0]); s=np.sort(v,1); G.append(s[:,-1]-s[:,-2]); D.append(np.abs(lp-lq)[:,0])
    K,A,G,D=map(np.concatenate,(K,A,G,D))
    print(json.dumps(dict(ref=os.path.basename(sys.argv[2]),run=os.path.basename(sys.argv[3]),positions=len(K),kld_mean=float(K.mean()),kld_median=float(np.median(K)),kld_p99=float(np.quantile(K,.99)),kld_max=float(K.max()),top1_pct=round(100*A.mean(),3),top1_diff=int((~A).sum()),gap_where_top1_differs=[round(float(x),3) for x in np.sort(G[~A])[-3:]],identical_pct=round(100*float((D==0).mean()),2))))
