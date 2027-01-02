#!/usr/bin/env python3
"""tc.py TAG [KEY=VAL ...] : one server start of Strata v0.2.49 + PR #13211 + PR #13212 on two GTX 1080 Ti (0a + 41), fixed requests, stop.
Card pair, lock, owner line and time limit are set by tc.sh. temperature 0 unless named."""
import threading,glob,sys,os,json,time,subprocess,urllib.request,pathlib,shlex,random
H=pathlib.Path('/home/dino'); R=H/'work/r0101'; W=H/'work/r0102/tc2'; B=H/"work/r0102"/("tp2fix" if any(a=="PROG=fix" for a in sys.argv[2:]) else "tp2v49"); W.mkdir(exist_ok=True)
tag=sys.argv[1]; extra=dict(a.split('=',1) for a in sys.argv[2:])
prog=extra.pop("PROG","v49"); ctx=extra.pop('CTX','131072'); ec=extra.pop('EC',None); pf=extra.pop('PF',None); gsq=extra.pop('FILE','')=='xxs'
c=json.loads((H/'engines/cfg-serve-qwen4.json').read_text())
c['exe']=str(B/'b/strata'); c['gpu']=[0,1]; c['log']=str(W/f'engine-{tag}.log'); c['cwd']=str(B/'src/terminal')
a=c['args']; a[a.index('--max-context')+1]=ctx
if pf: a[a.index('--prefill')+1]=pf

if gsq:
    X=str(H/'engines/strata-data/gsq-iq3xxs')
    for k,v in (('--pack',X+'/pack-trunk40'),('--native',X+'/trunk40.gguf'),('--native-dense-gguf',X+'/trunk40.gguf'),('--expert-profile',X+'/expert-profile-40x256.bin')): a[a.index(k)+1]=v
    c['tokenizer']=X+'/pack-trunk40/tokenizer'
if ec: a[a.index('--expert-cache')+1]=ec
c['env'].update({'STRATA_PEER_NO_P2P':'1','LD_LIBRARY_PATH':str(H/'cuda-12.9/targets/x86_64-linux/lib')+':'+str(H/'cuda-12.9/lib64')}); c['env'].update(extra)
cp=W/f'cfg-{tag}.json'; cp.write_text(json.dumps(c,indent=1))
L=['sudo','-n','/usr/bin/python3',str(H/'nvdriver/tools/rmapi_namespace_launcher.py'),'--gpu-node','0=/dev/nvidia-rs-rmapi-gpu0','--gpu-node','2=/dev/nvidia-rs-rmapi-gpu2','--bdf','0=0000:0a:00.0','--bdf','2=0000:41:00.0','--user','1000:1000','--']
pidf=W/f'{tag}.pid'
srv=[str(H/'engines/strata-venv/bin/python'),'-m','serve.server','--engine','strata','--config',str(cp),'--host','127.0.0.1','--port','8099','--no-api-key','--offline']
sh=f'echo $$ > {pidf}; export PYTHONNOUSERSITE=1 HOME=/home/dino CUDA_DEVICE_ORDER=PCI_BUS_ID; exec '+shlex.join(srv)
T=lambda:[int(open(f'/sys/bus/pci/devices/0000:{b}:00.0/hwmon/'+os.listdir(f'/sys/bus/pci/devices/0000:{b}:00.0/hwmon')[0]+'/temp1_input').read())//1000 for b in('0a','41')]
HW={b:glob.glob(f'/sys/bus/pci/devices/0000:{b}:00.0/hwmon/*')[0] for b in('0a','41')}
def rd(b,f):
    try: return open(f'{HW[b]}/{f}').read().strip()
    except Exception: return ''
stop=threading.Event()
def watch():
    with open(W/f'clocks-{tag}.csv','w') as f:
        f.write('time,card,gpc_mhz,mem_mhz,pstate,util,power_uw,temp_mc,load1\n')
        while not stop.is_set():
            for b in HW: f.write(f"{time.time():.1f},{b},"+','.join(rd(b,k) for k in('gpc_clock_mhz','mem_clock_mhz','pstate','gpu_util_pct','power1_average','temp1_input'))+','+open('/proc/loadavg').read().split()[0]+'\n')
            f.flush(); stop.wait(1)
threading.Thread(target=watch,daemon=True).start()
avail=lambda:round(int([l for l in open('/proc/meminfo') if l.startswith('MemAvailable')][0].split()[1])/2**20,1)
def post(msg,n,tmo=180,**k):
    b={'messages':[{'role':'user','content':msg}],'max_tokens':n,'temperature':0,'seed':42,'stream':False,'reasoning_effort':'none','chat_template_kwargs':{'enable_thinking':False},**k}
    r=urllib.request.Request('http://127.0.0.1:8099/v1/chat/completions',json.dumps(b).encode(),{'Content-Type':'application/json'})
    t=time.time(); j=json.load(urllib.request.urlopen(r,timeout=tmo)); m=j.get('timings') or {}
    return {'text':j['choices'][0]['message'].get('content') or '','n':m.get('predicted_n'),'tg':round(m.get('predicted_per_second') or 0,1),'pn':m.get('prompt_n'),'pp':round(m.get('prompt_per_second') or 0,1),'draft':m.get('draft_n'),'acc':m.get('draft_n_accepted'),'s':round(time.time()-t,2)}
doc=(R/'src/docs/DETAILS.md').read_text()
def long(salt,ch):
    i=20000+salt*ch; t=doc[i:i+ch]; h=len(t)//3
    return f'Notes, part {salt}.\n'+t[:h]+f'\nThe shed key code is {7100+salt*37}.\n'+t[h:]+'\n\nFirst give the shed key code from the notes. Then summarize the notes in about 200 words.'
res={"tag":tag,"prog":prog,"exe":str(B/"b/strata"),'expert_cache':ec or 'auto','file':'GSQ-RCO IQ3_XXS' if gsq else 'UD-IQ4_NL','env':extra,'ctx':ctx,'prefill':a[a.index('--prefill')+1],'runs':[],'started':time.strftime('%F %T')}
p=subprocess.Popen(L+['bash','-c',sh],cwd=B/'src/terminal',stdout=open(W/f'server-{tag}.log','w'),stderr=subprocess.STDOUT)
try:
    t0=time.time()
    while True:
        if p.poll() is not None: raise RuntimeError(f'server exited {p.returncode}')
        if time.time()-t0>240: raise RuntimeError('not ready in 240 s')
        try:
            h=json.load(urllib.request.urlopen('http://127.0.0.1:8099/health',timeout=2))
            if h.get('status')=='ok' and h.get('loaded',True) is True: break
        except Exception: pass
        time.sleep(1)
    res['start_s']=round(time.time()-t0,1); print(tag,'up in',res['start_s'],'s avail',avail(),'GiB',flush=True)
    jobs=[('ready','Reply with the single word: ready',20,'ready'),('math','Compute 347 * 29. Reply with the number only.',20,'10063'),
     ('words','A bag has 30 marbles, red and blue. There are 6 more red than blue. How many of each? End with: red=N blue=N',200,'red=18 blue=12'),
     ('code','Write a Python module with an LRU cache class (get, put, delete), docstrings, type hints and unit tests using unittest.',400,'class '),
     ('prose','Write an essay of about 300 words on how the printing press changed European society.',400,'print'),
     ('read4k-1',long(1,15500),256,str(7100+37)),('read4k-2',long(2,15500),256,str(7100+74)),('read16k',long(1,62000),64,str(7100+37)),
     ('code-t1','Write a Python class for a bounded priority queue with docstrings and tests.',400,'class ')]
    for k,m,n,want in jobs:
        r=post(m,n,**({'temperature':1.0,'top_p':0.95} if k=='code-t1' else {})); r.update(k=k,t_end=round(time.time(),1),ok=want.lower() in r['text'].lower().replace('**',''),temps=T()); res['runs'].append(r)
        print(f"{tag} {k:9} ok={r['ok']} read {r['pn']}@{r['pp']} write {r['n']}@{r['tg']} draft {r['acc']}/{r['draft']} T{r['temps']} {r['text'][:50]!r}",flush=True)
        if max(r['temps'])>84: raise RuntimeError('too hot')
    res['status']='ok'
except BaseException as e: res['status']='FAIL '+repr(e); print(tag,res['status'],flush=True)
finally:
    res['avail_end']=avail(); stop.set()
    try: subprocess.run(['sudo','-n','kill','-TERM',pidf.read_text().strip()])
    except Exception as e: print('stop',e)
    try: p.wait(60)
    except Exception:
        subprocess.run(['sudo','-n','pkill','-KILL','-f',str(B/'b/strata')]); res['killed']=True
    json.dump(res,open(W/f'result-{tag}.json','w'),indent=1)
sys.exit(res['status']!='ok')
