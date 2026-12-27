"""Both 1080 Tis, one Qwen4 engine each, requests back to back on each card. usage: pair.py default|split seconds"""
import importlib.util, json, sys, threading, time, os, subprocess
W="/home/dino/engines/strata-w0"; mode, secs = sys.argv[1], float(sys.argv[2]); out=f"{W}/runs/tr-pair-{mode}"; os.makedirs(out, exist_ok=True)
def mod(name, node, bdf):
    s=importlib.util.spec_from_file_location(name, f"{W}/q4_bench_tr.py"); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
    m.LAUNCH=[x.replace("2=/dev/nvidia-rs-rmapi-gpu2", node).replace("2=0000:41:00.0", bdf) for x in m.LAUNCH]; return m
A=mod("a","0=/dev/nvidia-rs-rmapi-gpu0","0=0000:0a:00.0"); B=mod("b","2=/dev/nvidia-rs-rmapi-gpu2","2=0000:41:00.0")
P5=(["--pool-workers","5","--pool-cores","1,2,3,4,5"],["--host-core","last","--pool-workers","5","--pool-cores","6,7,8,9,10"])
P10=(["--pool-workers","10","--pool-cores","1,2,3,4,5,13,14,15,16,17"],["--host-core","last","--pool-workers","10","--pool-cores","6,7,8,9,10,18,19,20,21,22"])
v=mode.split("-")[0]; X={"default":([],[]),"split":P5,"die5":P5,"die10":P10}[v]
if v.startswith("die"):   # the whole process stays on its card's die, SMT siblings included
    A.LAUNCH=["taskset","-c","0-5,12-17"]+A.LAUNCH; B.LAUNCH=["taskset","-c","6-11,18-23"]+B.LAUNCH
tok=A.load_tok(); E=[]; R=[[],[]]; wall=[0,0]; err=[]
try:
    for i,(m,x) in enumerate(((A,X[0]),(B,X[1]))):   # one at a time: each engine fits its cache to the free memory
        e=m.Eng(m.COMMON+["--gpu","0","--mtp",m.MTP]+x, f"{out}/engine{i}.log"); E.append(e); e.wait_ready(150); print("ready", i, flush=True)
    def loop(i,m,end):
        try:
            k=0
            while time.time()<end:
                ids,_=m.chat(tok, m.DECODE_USERS[k%len(m.DECODE_USERS)], f"pair-{k}", "high"); t,d=E[i].gen(ids,256,tmo=120)
                R[i].append(dict(d, text=tok.decode(t), ok=m.judge(tok.decode(t))[0])); k+=1
            wall[i]=time.time()-t0
        except Exception as e: err.append(f"{i}: {e}")
    for i,m in enumerate((A,B)): E[i].gen(m.chat(tok,"Say hello.",f"w{i}","high")[0],16,tmo=60)
    solo=[]
    for i,m in enumerate((A,B)):   # each card alone first, the other engine loaded but idle
        ds=[E[i].gen(m.chat(tok,u,f"solo{u[:9]}","high")[0],256,tmo=60)[1]["tg_tps"] for u in m.DECODE_USERS[:3]]; solo.append(ds)
    print("one at a time", solo, flush=True)
    t0=time.time(); th=[threading.Thread(target=loop,args=(i,m,t0+secs)) for i,m in enumerate((A,B))]; [t.start() for t in th]; [t.join() for t in th]
finally:
    for e in E:
        try: e.close()
        except Exception as x: err.append(str(x))
    json.dump(dict(mode=mode,flags=X,solo=locals().get("solo"),runs=R,wall=wall,err=err), open(f"{out}/result.json","w"))
import statistics as st
for i in (0,1): print("card","0a 41".split()[i],"n",len(R[i]),"decode median",st.median(r["tg_tps"] for r in R[i]),"delivered",round(256*0+sum(r["generated"] for r in R[i])/wall[i],1),"ok",sum(r["ok"] for r in R[i]))
print("PAIR",mode,"combined decode",round(sum(st.median(r["tg_tps"] for r in x) for x in R),1),"combined delivered",round(sum(sum(r["generated"] for r in R[i])/wall[i] for i in (0,1)),1),"err",err,flush=True)
