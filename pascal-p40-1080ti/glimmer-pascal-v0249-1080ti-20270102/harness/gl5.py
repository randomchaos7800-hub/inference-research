#!/usr/bin/env python3
"""gl.py TAG CARD MODEL [draft=FILE] [suffix=0] [set=prose|all] [temps=0,1] [long=2]
One start of the official strata-glimmer 0.1.101 CUDA 12 package (v0.2.49), same arguments as Strata's own launcher, no environment settings. Fixed prompts, then quit."""
import sys,os,glob,json,time,subprocess,threading,pathlib
B=pathlib.Path('/home/dino/work/g0102'); P=next((B/'pkg').rglob('strata-glimmer')); M=pathlib.Path('/home/dino/models/glimmer15')
tag,card,model=sys.argv[1:4]; kw=dict(a.split('=',1) for a in sys.argv[4:])
if kw.get('bin')=='C': P=B/'brC/b/strata-glimmer'   # our #11046 branch; libraries from the same CUDA 12 package
LIB=B/'pkg'
N={'0b':1,'41':2}[card]; bus=f'0000:{card}:00.0'; hw=glob.glob(f'/sys/bus/pci/devices/{bus}/hwmon/*')[0]
O=B/'runs'/tag; O.mkdir(parents=True,exist_ok=True)
L=['sudo','-n','/usr/bin/python3','/home/dino/nvdriver/tools/rmapi_namespace_launcher.py','--gpu-node',f'{N}=/dev/nvidia-rs-rmapi-gpu{N}','--bdf',f'{N}={bus}','--user','1000:1000','--']
args=['--model',str(M/model),'--ctx','32768','--parallel','1','--kv','auto','--serve']
if 'draft' in kw: args+=['--draft',str(M/kw['draft'])]
if 'suffix' in kw: args+=['--suffix',kw['suffix']]
cmd=L+['env',f'LD_LIBRARY_PATH={LIB}','CUDA_DEVICE_ORDER=PCI_BUS_ID',str(P)]+args
err=open(O/'engine.log','w'); (O/'cmd.txt').write_text(' '.join(args)+'\n')
p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,text=True,bufsize=1)
stop=False; mx={'temp':0}
def watch():
    f=open(O/'card.csv','w'); f.write('t,'+','.join(K)+',ram_avail_mib\n')
    while not stop:
        v=[]
        for k in K:
            try:v.append(open(f'{hw}/{k}').read().strip())
            except OSError:v.append('')
        ram=next(int(l.split()[1])//1024 for l in open('/proc/meminfo') if l.startswith('MemAvailable'))
        f.write(f'{time.time():.0f},'+','.join(v)+f',{ram}\n'); f.flush()
        t=int(v[-1] or 0)//1000; mx['temp']=max(mx['temp'],t)
        if t>=86 or ram<2500: print('STOP: temp',t,'ram',ram,flush=True); p.terminate()
        time.sleep(1)
K=['gpc_clock_mhz','mem_clock_mhz','gpu_util_pct','power1_average','temp1_input']
threading.Thread(target=watch,daemon=True).start()
t0=time.time()
def rd(pred,tmo):
    while True:
        l=p.stdout.readline()
        if not l: raise SystemExit(f'{tag}: engine ended, rc={p.poll()} '+open(O/"engine.log").read()[-600:])
        if l.startswith(('ERR','FAIL')): raise SystemExit(f'{tag}: {l}')
        if pred(l): return l
        if time.time()-tmo[0]>tmo[1]: p.terminate(); raise SystemExit(f'{tag}: timeout')
rd(lambda l:l.startswith('READY'),(t0,240)); print(tag,'ready',round(time.time()-t0,1),'s',flush=True)
res=[]
def gen(name,temp,n,rep=0):
    ids=(B/'ids'/f'{name}.ids').read_text().strip(); toks=[]
    smp='temperature=0 top_k=1' if temp==0 else f'temperature={temp}'
    p.stdin.write(f'GEN {n} {smp} ignore_eos=1 cache_prompt=0 seed=1 {ids}\n'); p.stdin.flush()
    def one(l):
        if l.startswith('T '): toks.append(int(l.split()[1]))
        return l.startswith('DONE')
    f=rd(one,(time.time(),200)).split()
    r=dict(name=name,temp=temp,rep=rep,gen=int(f[1]),prompt=int(f[2]),read=round(int(f[2])/float(f[3])*1e3,2),write=round(int(f[1])/float(f[4])*1e3,2),acc=f[6],off=f[7],cached=f[8],raw=' '.join(f),ids=toks)
    res.append(r); print(tag,name,f't={temp}','read',r['read'],'write',r['write'],f"draft {f[6]}/{f[7]}",'cached',f[8],flush=True)
    (O/'results.json').write_text(json.dumps(res))
S=['d0','d1','d2','d3','d4']+(['c1','c2','copy'] if kw.get('set')=='all' else [])
gen('d0',0,16,-1)
for t in [float(x) if x!='0' else 0 for x in kw.get('temps','0,1').split(',')]:
    for s in S: gen(s,t,256)
    for i in range(int(kw.get('long','2')) if t==0 else 1): gen('long4k',t,256,i)
p.stdin.write('QUIT\n'); p.stdin.flush()
try:p.wait(20)
except Exception:p.terminate()
stop=True
import statistics as st
for t in sorted({r['temp'] for r in res}):
    q=[r for r in res if r['temp']==t and r['rep']>=0]; pr=[r['write'] for r in q if r['name'][0]=='d']; lo=[r for r in q if r['name']=='long4k']
    print(f"SUM {tag} t={t}: prose write median {st.median(pr)} ({min(pr)} to {max(pr)}); others {[(r['name'],r['write']) for r in q if r['name'][0]=='c']}; 4K read {[r['read'] for r in lo]} write {[r['write'] for r in lo]}; max temp {mx['temp']}",flush=True)
