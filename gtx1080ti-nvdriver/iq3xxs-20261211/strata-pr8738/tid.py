#!/usr/bin/env python3
# tid.py TAG OUT.jsonl -- greedy identity prompts (no tag, so identical text across arms), no speculative decoding
import json,sys,time,hashlib,urllib.request
tag,out=sys.argv[1:3]
def chat(p,n):
    body=json.dumps({"messages":[{"role":"user","content":p}],"max_tokens":n,"temperature":0,"seed":1,"stream":False,"reasoning_effort":"none","chat_template_kwargs":{"enable_thinking":False}}).encode()
    j=json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8099/v1/chat/completions",body,{"Content-Type":"application/json"}),timeout=1800))
    return j,j["choices"][0]["message"].get("content") or ""
def filler(n): return " ".join(f"Section {i}: The quick brown fox number {i} jumps over lazy dog {i*7} while the committee reviews budget item {i*13} and notes weather in city {i%17}." for i in range(1,n+1))
SUM="\n\nSummarize the text above in one sentence."
P={"id_chat":("Explain how the attention mechanism in a transformer works, for a smart high-school student.",160),
   "id_code":("Write a Python function that parses an ISO 8601 date-time string without any libraries, with a docstring and three unit tests.",160),
   "id_math":("A train leaves city A at 60 km/h. Two hours later a second train leaves A on the same track at 90 km/h. Work out step by step when and where the second catches the first.",160),
   "id_hamlet":("Summarize the plot of Hamlet in about 250 words and say what the play is really about.",160),
   "id_p4k":(filler(111)+SUM,64),"id_p16k":(filler(410)+SUM,64)}
f=open(out,"a")
chat("Say hello.",4)   # warmup
for k,(p,n) in P.items():
    j,c=chat(p,n); tm=j.get("timings",{})
    r=dict(tag=tag,kind=k,prompt_n=tm.get("prompt_n"),pp=round(tm.get("prompt_per_second") or 0,1),gen_n=tm.get("predicted_n"),draft_n=tm.get("draft_n"),sha=hashlib.sha256(c.encode()).hexdigest(),text=c)
    f.write(json.dumps(r)+"\n"); f.flush(); print(k,r["prompt_n"],r["gen_n"],r["sha"][:12],r["draft_n"],flush=True)
