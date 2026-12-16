#!/usr/bin/env python3
# tclient.py TAG OUT.jsonl  -- PR 8738 test client against 127.0.0.1:8099 (run on the bench).
# warmup (discarded) -> 3 greedy identity prompts (no tag) -> 2x fresh 4.4K -> 2x fresh ~16K (unique tag first => prompt cache cannot help)
import json,sys,time,glob,uuid,hashlib,urllib.request
tag,out=sys.argv[1:3]
HW=sorted(h for h in glob.glob('/sys/class/hwmon/hwmon*') if open(h+'/name').read().strip()=='nvdriver')
def rd(h,f):
    try: return int(open(h+'/'+f).read().split()[0])
    except Exception: return -1
def temps(): return [rd(h,'temp1_input')//1000 for h in HW]
def cool(limit=78,resume=70):
    if max(temps())>=limit:
        print(f"## PAUSE temp {temps()}",flush=True); n=0
        while max(temps())>resume and n<600: time.sleep(2); n+=1
def chat(prompt,n,utag=True):
    body=json.dumps({"messages":[{"role":"user","content":(str(uuid.uuid4())[:8]+" " if utag else "")+prompt}],"max_tokens":n,"temperature":0,"seed":1,"stream":False,"reasoning_effort":"none","chat_template_kwargs":{"enable_thinking":False}}).encode()
    t=time.time()
    r=urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8099/v1/chat/completions",body,{"Content-Type":"application/json"}),timeout=1800)
    j=json.load(r); j["wall"]=time.time()-t; j["content"]=j["choices"][0]["message"].get("content") or ""; return j
def filler(n): return " ".join(f"Section {i}: The quick brown fox number {i} jumps over lazy dog {i*7} while the committee reviews budget item {i*13} and notes weather in city {i%17}." for i in range(1,n+1))
SUM="\n\nSummarize the text above in one sentence."
IDP={"id_chat":"Explain how the attention mechanism in a transformer works, for a smart high-school student.",
     "id_code":"Write a Python function that parses an ISO 8601 date-time string without any libraries, with a docstring and three unit tests.",
     "id_math":"A train leaves city A at 60 km/h. Two hours later a second train leaves A on the same track at 90 km/h. Work out step by step when and where the second catches the first."}
f=open(out,"a")
def rec(kind,i,j,utag=True):
    tm=j.get("timings",{}); c=j["content"]
    r=dict(tag=tag,kind=kind,i=i,prompt_n=tm.get("prompt_n"),cache_n=tm.get("cache_n"),pp=round(tm.get("prompt_per_second") or 0,1),gen_n=tm.get("predicted_n"),tg=round(tm.get("predicted_per_second") or 0,2),draft_n=tm.get("draft_n"),acc=tm.get("draft_n_accepted"),wall=round(j["wall"],2),sha=hashlib.sha256(c.encode()).hexdigest(),text=c if kind.startswith("id_") else c[:80],temps=temps())
    f.write(json.dumps(r)+"\n"); f.flush(); print({k:v for k,v in r.items() if k not in("text","sha")},flush=True)
cool(); rec("warmup_4k",0,chat(filler(111)+SUM,8))
for k,p in IDP.items():
    cool(); rec(k,1,chat(p,160,utag=False),False)
for kind,secs in (("p4k",111),("p16k",410)):
    for i in (1,2):
        cool(); rec(kind,i,chat(filler(secs)+SUM,8))
