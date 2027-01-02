#!/usr/bin/env python3
"""ts.py TAG KIND [KEY=VAL ...]: one server start on the P40, fixed requests, stop. Lock, owner line and time limit come from ts.sh.
KIND: s-qwen s-nemo (Strata 0.1.101) | t-qwen t-nemo (Tenseries c1ce77b) | b96 b101 b100 (the 95B setup of Strata #13046) | fake
KEY=VAL goes into the engine's environment, except CTX=, SPEC=1 (drafting on), STEPS=a,b and RAM= (Strata --ram-gib).
Both engines get the same HTTP requests; speeds are taken from the stream by this client, the same way for both."""
import sys,os,json,time,subprocess,urllib.request,pathlib,shlex,glob,threading,statistics as st
H=pathlib.Path('/home/dino'); W=H/'work/ts0102'; R=W/'runs'; M=W/'models'
tag,kind=sys.argv[1:3]; kw=dict(a.split('=',1) for a in sys.argv[3:]); fake=kind=='fake' or 'FAKE' in os.environ
if fake: W=pathlib.Path(__file__).resolve().parent; R=W/'fake-runs'
ctx=kw.pop('CTX','65536'); spec=kw.pop('SPEC','0')=='1'; os.environ.update({'RN':kw.pop('RN')} if 'RN' in kw else {}); steps=kw.pop('STEPS','write,read,check').split(','); ram=kw.pop('RAM','30')
PORT=next(p for p in range(8100,8130) if __import__('socket').socket().connect_ex(('127.0.0.1',p)) and not __import__('subprocess').run(['ss','-Htan','sport','=',f':{p}'],capture_output=True,text=True).stdout.strip());   # a port with nothing on it, TIME_WAIT included
O=R/tag; O.mkdir(parents=True,exist_ok=True); env={'CUDA_DEVICE_ORDER':'PCI_BUS_ID','HOME':str(O/'home') if kind[0]=='t' else str(H),'PYTHONNOUSERSITE':'1'}
(O/'home').mkdir(exist_ok=True)
QW=str(M/'Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf'); NG=str(M/'Qwen4-35B-A3B-ngram-Q8_0.gguf'); NE=str(M/'NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-IQ3_S.gguf')
NE=str(M/kw.pop('NEMO')) if 'NEMO' in kw else NE
def find(d,n): return str(next(p for p in pathlib.Path(d).rglob(n) if p.is_file()))
cwd=W
if kind in('t-qwen','t-nemo'):
    b=W/'tenseries/bin'; env.update(PE_SLOT_CTX=ctx,PE_MODEL_NAME='m',PE_DRAFT='1' if spec else '0',**({'PE_NGRAM':NG} if kind=='t-qwen' else {'PE_USAGE_FILE':str(R/'nemo-usage')})); (spec and kind=='t-qwen') and env.update(PE_DRAFT_DIR=str(W/'heads/qwen4-35b-a3b')); env.update(kw)
    srv=[str(b/('pe-qwen4-sm61' if kind=='t-qwen' else 'pe-nemo-sm61')),QW if kind=='t-qwen' else NE,str(PORT),ctx,'1']
elif fake: srv=[sys.executable,str(W/'fake.py'),str(PORT)]
else:
    if kind=='s-qwen':
        c=json.loads((H/'engines/cfg-serve-qwen4.json').read_text()); a=c['args']; X=str(H/'engines/strata-data/gsq-iq3xxs'); e=str(W/'pk/strata-q4-lite/strata')
        for k,v in(('--pack',X+'/pack-trunk40'),('--native',X+'/trunk40.gguf'),('--native-dense-gguf',X+'/trunk40.gguf'),('--expert-profile',X+'/expert-profile-40x256.bin'),('--ple-gguf',NG),('--max-context',ctx),('--spec','2')): a[a.index(k)+1]=v   # this pack needs --spec 2 or more, so drafting off = no draft head and no suffix drafting
        if spec: a[a.index('--mtp')+1]=X+'/mtp-rt'
        else: i=a.index('--mtp'); del a[i:i+2]; a+=['--suffix-draft','0']
        c['tokenizer']=X+'/pack-trunk40/tokenizer'
    else:
        c=json.loads((H/'engines/cfg-serve-big.json').read_text()); a=c['args']
        if kind=='s-nemo':
            e=find(W/'pk','strata-nemochonk'); a[a.index('--model')+1]=NE; a[a.index('--ctx')+1]=ctx; c['user_args']=['--ram-gib',ram,'--spec','1' if spec else '0']
            if spec: c['user_args']+=['--dmtp5',c['nemochonk_dmtp5']]
            else: c.pop('nemochonk_dmtp5')
            for k in('NCX_TRUNK_DP','NCX_EXP_I8','NCX_SPEC_MTP'): c['env'].pop(k,None)
        else: e={'b96':c['exe'],'b101':find(W/'pk','strata-nemochonk'),'b100':str(H/'work/r0102/ncx100/strata-nemochonk')}[kind]; c['env']['NCX_SPEC_SAMPLED']='1'
    c['exe']=e; c['env']['LD_LIBRARY_PATH']=str(pathlib.Path(e).parent); c['env'].update(kw); c['log']=str(O/'engine.log'); c['model_name']='m'; c['gpu']=[0]
    (O/'cfg.json').write_text(json.dumps(c,indent=1)); cwd=H/'work/g0102/app/terminal'
    srv=[str(H/'engines/strata-venv/bin/python'),'-m','serve.server','--engine','strata','--config',str(O/'cfg.json'),'--host','127.0.0.1','--port',str(PORT),'--no-api-key','--offline']
if 'DRY' in os.environ:   # show the start command, check that every file in it exists, start nothing
    fs=[x for x in srv+(a+c.get('user_args',[])+[c['exe'],c['tokenizer']] if kind[0] in 'sb' else list(env.values())) if x.startswith('/') and 'runs/' not in x]; print(tag,kind,'MISSING' if [x for x in fs if not os.path.exists(x)] else 'files ok',[x for x in fs if not os.path.exists(x)]); sys.exit()
L=[] if fake else ['sudo','-n','/usr/bin/python3',str(H/'nvdriver/tools/rmapi_namespace_launcher.py'),'--gpu-node','1=/dev/nvidia-rs-rmapi-gpu1','--bdf','1=0000:0b:00.0','--user','1000:1000','--']
pidf=O/'pid'; sh=f'echo $$ > {pidf}; export '+' '.join(f'{k}={shlex.quote(v)}' for k,v in env.items())+'; exec '+shlex.join(srv)
(O/'cmd.txt').write_text(sh+'\n')
hw=(glob.glob('/sys/bus/pci/devices/0000:0b:00.0/hwmon/*') or [None])[0]; HK=['gpc_clock_mhz','mem_clock_mhz','gpu_util_pct','power1_average','temp1_input']; mx={'temp':0,'ram':1e9}; done=False; hot=[]
def watch():
    with open(O/'card.csv','w') as f:
        f.write('t,'+','.join(HK)+',ram_avail_mib\n')
        while not done:
            v=[]
            for k in HK:
                try: v.append(open(f'{hw}/{k}').read().strip())
                except (OSError,TypeError): v.append('')
            av=next(int(l.split()[1])//1024 for l in open('/proc/meminfo') if l.startswith('MemAvailable')); f.write(f'{time.time():.0f},'+','.join(v)+f',{av}\n'); f.flush()
            t=int(v[-1] or 0)//1000; mx['temp']=max(mx['temp'],t); mx['ram']=min(mx['ram'],av)
            if t>84 or av<2000: hot.append(f'temp {t} ram {av}'); stop(); return
            time.sleep(1)
def stop():
    try: pid=int(pidf.read_text()); subprocess.run(([] if fake else ['sudo','-n'])+['kill','-TERM',str(pid)])
    except Exception as e: print('stop',e)
def ask(msg,n,temp=0,tmo=240):
    b={'model':'m','messages':[{'role':'user','content':msg}],'max_tokens':n,'temperature':temp,'seed':42,'stream':True,'stream_options':{'include_usage':True},'cache_prompt':False,'reasoning_effort':'none','chat_template_kwargs':{'enable_thinking':False}}
    r=urllib.request.Request(f'http://127.0.0.1:{PORT}/v1/chat/completions',json.dumps(b).encode(),{'Content-Type':'application/json'}); t=time.time(); f=l=None; tx=th=''; u={}; tm=None; fin=None
    for x in urllib.request.urlopen(r,timeout=tmo):
        if not x.startswith(b'data: {'): continue
        d=json.loads(x[6:]); u=d.get('usage') or u; tm=d.get('timings') or tm
        if d.get('error'): raise RuntimeError(str(d['error'])[:200])
        for c in d.get('choices') or []:
            y=c.get('delta') or {}; p,q=y.get('content') or '',y.get('reasoning_content') or ''; fin=c.get('finish_reason') or fin
            if p or q: l=time.time(); f=f or l
            tx+=p; th+=q
    k=u.get('completion_tokens') or 0; pn=u.get('prompt_tokens') or 0; f=f or time.time(); l=l or f
    return dict(text=tx,think=len(th),n=k,pn=pn,cached=(u.get('prompt_tokens_details') or {}).get('cached_tokens'),ttft=round(f-t,3),read=round(pn/(f-t),1),write=round((k-1)/(l-f),1) if k>1 and l>f else None,own=tm,fin=fin)
W5=['Write an essay of about 300 words on how the printing press changed European society.','Explain in detail how a lighthouse helps ships at night, in several paragraphs.','Write a Python module with an LRU cache class (get, put, delete), docstrings, type hints and unit tests using unittest.','Write a C program that reads a text file and prints the ten most common words, with comments.','Write a short story of about 300 words about a dog who finds an old radio on the beach.']
CHK=[('mul','Compute 347 * 29. Reply with the number only.','10063'),('marbles','A bag has 30 marbles, red and blue. There are 6 more red than blue. How many of each? End with: red=N blue=N','red=18 blue=12'),('capital','What is the capital of Australia? One word.','canberra')]
PROBE=[('Reply with the single word: banana','banana'),('Reply with exactly one word: yes','yes'),('Say only the word: done','done'),('Repeat this word and nothing else: lantern','lantern'),('What is 17 + 26? Number only.','43'),('What is 144 / 12? Number only.','12'),('What is the capital of Japan? One word.','tokyo'),('What is the chemical symbol for gold? Symbol only.','au'),('How many legs does a spider have? Number only.','8'),('Opposite of hot? One word.','cold'),('Translate to French, one word: dog','chien'),('Which planet is closest to the sun? One word.','mercury'),('Spell "cat" backwards.','tac'),('What year did the Titanic sink? Number only.','1912'),('Who wrote Hamlet? Last name only.','shakespeare'),('Is 91 a prime number? Answer yes or no.','no'),('What is 9 squared? Number only.','81'),('What color do you get by mixing blue and yellow? One word.','green')]
src=''.join(open(f,errors='replace').read() for f in sorted(glob.glob(str(H/'work/g0102/app/terminal/serve/*.py') if not fake else '/usr/lib64/python3*/a*.py'))[:40])
def long(tok,salt):   # text with the code in the middle; about 3.6 characters per token, the exact count is in the answer's usage
    n=int(tok*3.6); i=salt*7001; t=src[i:i+n]; h=n//2
    return f'Files, part {salt}.\n'+t[:h]+f'\n# The shed key code is {7100+salt*37}.\n'+t[h:]+'\n\nFirst give the shed key code from the files. Then summarize the files in about 200 words.',str(7100+salt*37)
res=dict(tag=tag,kind=kind,ctx=ctx,spec=spec,extra=kw,srv=srv,started=time.strftime('%F %T'),runs=[])
def rec(k,m,n,want=None,temp=0):
    r=ask(m,n,temp); r.update(k=k,temp=temp,ok=None if want is None else want.lower() in (r['text'].lower().replace('**','').replace(',',''))); res['runs'].append(r)
    print(f"{tag} {k:9} t={temp} ok={r['ok']} read {r['pn']}@{r['read']} (cached {r['cached']}) write {r['n']}@{r['write']} {r['fin']} {r['text'][:46]!r}",flush=True); (O/'result.json').write_text(json.dumps(res,indent=1))
threading.Thread(target=watch,daemon=True).start()
p=subprocess.Popen(L+['bash','-c',sh],cwd=cwd,stdout=open(O/'server.log','w'),stderr=subprocess.STDOUT)
try:
    t0=time.time()
    while True:
        if p.poll() is not None: raise RuntimeError(f'server exited {p.returncode}: '+open(O/'server.log').read()[-500:])
        if time.time()-t0>420: raise RuntimeError('not ready in 420 s')
        try:
            h=json.load(urllib.request.urlopen(f'http://127.0.0.1:{PORT}/health',timeout=2))
            if h.get('status')=='ok' and h.get('loaded',True) is True: break
        except Exception: pass
        time.sleep(1)
    res['start_s']=round(time.time()-t0,1); print(tag,'up in',res['start_s'],'s, lowest free RAM',mx['ram'],'MiB',flush=True)
    rec('warm','Reply with the single word: ready',20,'ready')
    if 'issue' in steps:
        for T in(0,1.0):
            for i in(0,1,2,4): rec(f'w{i}',W5[i],400,temp=T)
    if 'write' in steps:
        for i,m in enumerate(W5): rec(f'w{i}',m,256)
    if 'write1' in steps:
        for i in(0,2,4): rec(f'w{i}',W5[i],256,temp=1.0)
    if 'probe' in steps:
        for i in(1,2): rec(f'ready{i}','Reply with the single word: ready',20,'ready')
        for i,(m,w) in enumerate(PROBE): rec(f'p{i}',m,60,w)
    if 'check' in steps:
        for k,m,w in CHK: rec(k,m,900 if 'nemo' in kind else 200,w)
    if 'read' in steps:
        for tok,salt in((4000,1),(4000,2),(15000,3),(30000,4)): m,w=long(tok,salt); rec(f'r{tok//1000}k',m,int(os.environ.get('RN') or (500 if 'nemo' in kind else 128)),w)   # the 95B thinks first, also with thinking off in Tenseries
    res['status']='ok'
except BaseException as e: res['status']='FAIL '+repr(e)[:600]; print(tag,res['status'],flush=True)
finally:
    res.update(hot=hot,max_temp=mx['temp'],min_ram_mib=mx['ram'],ended=time.strftime('%F %T')); stop()
    try: p.wait(60)
    except Exception: res['killed']=True; subprocess.run(['sudo','-n','pkill','-KILL','-P',pidf.read_text().strip()]); p.kill()
    done=True; (O/'result.json').write_text(json.dumps(res,indent=1))
    w=[r['write'] for r in res['runs'] if r['k'][0]=='w' and r['k']!='warm' and r['temp']==0 and r['write']]
    print(f"SUM {tag}: write t0 median {st.median(w) if w else None} {w}; read {[(r['pn'],r['read']) for r in res['runs'] if r['k'][0]=='r']}; checks {sum(bool(r['ok']) for r in res['runs'] if r['ok'] is not None)}/{sum(r['ok'] is not None for r in res['runs'])}; max {mx['temp']} C, min RAM {mx['ram']} MiB; {res['status'][:60]}",flush=True)
sys.exit(res['status']!='ok')
