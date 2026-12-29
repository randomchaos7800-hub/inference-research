#!/usr/bin/env python3
"""loadtest.py qwen|big|both [reps]: same prompt/length on each; streams, reports TTFT and decode tok/s from usage + clock."""
import json,sys,time,threading,urllib.request,re,os
key=[l.split('=',1)[1].strip().strip('"') for l in open(os.path.expanduser('~/.env')) if l.startswith('API_KEY=')][0]
P={'qwen':('http://BENCH:8040/v1','qwen4-35b-a3b'),'big':('http://BENCH:8041/v1','nemochonk-compact')}
T="Explain step by step how a B-tree handles insertion with node splitting, then write a complete Python class with insert, search and an in-order iterator."
def one(w,n,tag,long=False):
    url,m=P[w]; txt=T
    if long: txt="Notes (%s):\n"%tag+" ".join("Item %d of the log records value %d."%(i,i*7%1013) for i in range(700))+"\n\n"+T
    b={'model':m,'messages':[{'role':'user','content':txt}],'max_tokens':n,'temperature':0,'stream':True,'stream_options':{'include_usage':True}}
    r=urllib.request.Request(url+'/chat/completions',json.dumps(b).encode(),{'Authorization':'Bearer '+key,'Content-Type':'application/json'})
    t0=time.time();tf=None;tl=None;u={}
    for l in urllib.request.urlopen(r,timeout=300):
        if not l.startswith(b'data: {'): continue
        d=json.loads(l[6:]); u=d.get('usage') or u
        c=(d.get('choices') or [{}])[0].get('delta') or {}
        if c.get('content') or c.get('reasoning_content') or c.get('reasoning'):
            tf=tf or time.time(); tl=time.time()
    ct=u.get('completion_tokens',0); pt=u.get('prompt_tokens',0)
    return dict(m=w,prompt=pt,ttft=round(tf-t0,2),pp=round(pt/(tf-t0)),out=ct,tps=round((ct-1)/(tl-tf),1),t0=t0,t1=time.time())
def run(ws,reps,long,n=700):
    res=[]
    def loop(w):
        for i in range(reps): res.append(one(w,n,f'{w}{i}{time.time()}',long))
    th=[threading.Thread(target=loop,args=(w,)) for w in ws]; [t.start() for t in th]; [t.join() for t in th]
    return res
if __name__=='__main__':
    ws=['qwen','big'] if sys.argv[1]=='both' else [sys.argv[1]]; reps=int(sys.argv[2]) if len(sys.argv)>2 else 3
    for long in (False,True):
        for r in run(ws,reps,long): print('long ' if long else 'short',json.dumps({k:v for k,v in r.items() if k not in('t0','t1')}),flush=True)
