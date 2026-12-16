import json,os,sys,time,urllib.request
key=os.environ["QK"]; url="http://<lan-ip>:8040/v1/chat/completions"
prompts=["Write a detailed explanation of how a refrigerator works, about 300 words.","Explain the history of the printing press in about 300 words."]
for p in prompts:
    body=json.dumps({"model":"qwen4-35b-a3b","messages":[{"role":"user","content":p}],"max_tokens":300,"temperature":0,"stream":True,"stream_options":{"include_usage":True}}).encode()
    req=urllib.request.Request(url,data=body,headers={"Content-Type":"application/json","Authorization":"Bearer "+key})
    t0=time.time(); first=None; n=0; usage=None; text=""
    with urllib.request.urlopen(req,timeout=300) as r:
        for line in r:
            line=line.decode().strip()
            if not line.startswith("data:"): continue
            d=line[5:].strip()
            if d=="[DONE]": break
            j=json.loads(d)
            if j.get("usage"): usage=j["usage"]
            for c in j.get("choices",[]):
                delta=c.get("delta",{}); s=(delta.get("content") or "")+(delta.get("reasoning_content") or "")
                if s:
                    if first is None: first=time.time()
                    n+=1; text+=s
    t1=time.time()
    ct=usage["completion_tokens"] if usage else n
    print(f"completion_tokens={ct} wall={t1-t0:.2f}s ttft={first-t0:.2f}s decode_tok/s={(ct-1)/(t1-first):.1f} e2e_tok/s={ct/(t1-t0):.1f} text_start={text[:60]!r}")
