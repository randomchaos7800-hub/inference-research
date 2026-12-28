#!/usr/bin/env python3
"""Ask a running Maya server questions with known answers. usage: ask.py out.json"""
import json, re, sys, time, urllib.request
U="http://127.0.0.1:8092/v1/chat/completions"
facts="\n".join(f"Shelf {i} holds {i*7%50+3} blue jars and {i*3%40+2} red jars." for i in range(1,161))
T=[("capital","What is the capital of Australia? One short sentence.",r"Canberra",300),
 ("math","What is 17 times 23? Give only the number.",r"\b391\b",600),
 ("code","Write a Python function is_prime(n). Only code.",r"def is_prime",900),
 ("moe","Summarize the key ideas of mixture-of-experts language models for a curious engineer, in five short paragraphs.",r"(?i)expert",900),
 ("needle",f"{facts}\nThe passphrase is amber-falcon-1863.\n{facts}\n\nWhat is the passphrase? Reply with the passphrase only.",r"amber-falcon-1863",600)]
out=[]
for name,q,rx,n in T:
    b=json.dumps({"model":"nemochonk-nano-95b","messages":[{"role":"user","content":q}],"temperature":0,"max_tokens":n,"reasoning_effort":"low","stream":False}).encode()
    t=time.time()
    try:
        d=json.load(urllib.request.urlopen(urllib.request.Request(U,b,{"Content-Type":"application/json"}),timeout=240))
        m=d["choices"][0]["message"]; tx=(m.get("content") or ""); al=tx+(m.get("reasoning_content") or "")
        asc=sum(c.isascii() for c in al)/max(1,len(al))
        r=dict(name=name,ok=bool(re.search(rx,tx)),ascii=round(asc,3),sec=round(time.time()-t,1),usage=d.get("usage"),timings=d.get("timings"),text=tx,reasoning=m.get("reasoning_content"))
    except Exception as e: r=dict(name=name,ok=False,error=repr(e)[:300],sec=round(time.time()-t,1))
    out.append(r); print(name,"OK" if r["ok"] else "WRONG",r.get("ascii"),r["sec"],"s",r.get("usage"),(r.get("text") or r.get("error") or "")[:90].replace("\n"," "),flush=True)
json.dump(out,open(sys.argv[1],"w"),indent=1)
