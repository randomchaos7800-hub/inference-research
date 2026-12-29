"""llama-server test: load, answers, reply speed, prompt speed. usage: ll.py OUTDIR T0FILE BUDGET_S -- server command..."""
import json,os,re,signal,statistics as st,subprocess,sys,time,urllib.request
O,T0,B=sys.argv[1],float(open(sys.argv[2]).read()),float(sys.argv[3]); cmd=sys.argv[5:]; os.makedirs(O,exist_ok=True)
U=f"http://127.0.0.1:{cmd[cmd.index('--port')+1]}"
def left(): return T0+B-time.time()
def post(p,b,t=300):
    return json.load(urllib.request.urlopen(urllib.request.Request(U+p,json.dumps(b).encode(),{"Content-Type":"application/json"}),timeout=max(5,min(t,left()))))
def say(*a): print(time.strftime("%T"),*a,flush=True)
log=open(O+"/server.log","w"); P=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,start_new_session=True); R={"cmd":cmd,"answers":[],"decode":[],"prompts":[]}; rc=0
try:
    t=time.time()
    while True:
        if P.poll() is not None: raise RuntimeError(f"server exited {P.returncode} while loading")
        if left()<60: raise RuntimeError("no time left while loading")
        try:
            if urllib.request.urlopen(U+"/health",timeout=3).status==200: break
        except OSError: pass
        time.sleep(1)
    R["load_s"]=round(time.time()-t,1); say("READY load_s",R["load_s"])
    fill=lambda n:"\n".join(f"Shelf {i} holds {i*7%50+3} blue jars and {i*3%40+2} red jars." for i in range(1,n+1))
    Q=[("capital","What is the capital of Australia? One short sentence.",r"Canberra",200,False),("math","What is 17 times 23? Give only the number.",r"\b391\b",200,False),
       ("math-think","A shop sells pens at 3 for 2 dollars. How many dollars do 27 pens cost? Give only the number at the end.",r"\b18\b",1500,True),
       ("code","Write a Python function is_prime(n). Only code.",r"def is_prime",500,False),("logic","Anna is older than Ben. Ben is older than Carl. Who is youngest? Answer with the name only.",r"Carl",200,False)]
    SEEDS=[int(x) for x in os.environ.get("SEEDS","").split()]  # set: only the coding questions, thinking, NVIDIA sampling
    if SEEDS: Q=[]
    if os.environ.get("ANS")=="0": Q=[]
    for name,q,rx,n,think in Q:
        d=post("/v1/chat/completions",{"messages":[{"role":"user","content":q}],"temperature":0,"max_tokens":n,"chat_template_kwargs":{"enable_thinking":think}}); m=d["choices"][0]["message"]; x=m.get("content") or ""
        R["answers"].append(dict(name=name,ok=bool(re.search(rx,x)),text=x,reasoning=m.get("reasoning_content"),usage=d.get("usage"),timings=d.get("timings"))); say("ANSWER",name,"OK" if R["answers"][-1]["ok"] else "WRONG",repr(x[:90]))
    for i,q in enumerate([] if SEEDS else ["Explain how a bicycle stays upright.","Describe how bread rises.","Explain why the sky is blue.","Describe how a refrigerator works.","Explain how tides happen."]):
        d=post("/v1/chat/completions",{"messages":[{"role":"user","content":q+" Write several paragraphs."}],"temperature":0,"max_tokens":int(os.environ.get("NREP",256)),"ignore_eos":True,"cache_prompt":False,"chat_template_kwargs":{"enable_thinking":False}}); tm=d["timings"]
        R["decode"].append(dict(tps=round(tm["predicted_per_second"],2),n=tm["predicted_n"],draft=tm.get("draft_n"),acc=tm.get("draft_n_accepted"),text=d["choices"][0]["message"].get("content"))); say("REPLY",i,R["decode"][-1]["tps"],"n",tm["predicted_n"])
    if os.environ.get("CODE"):
        R["code"]=[]
        for name,q in json.load(open(os.environ["CODE"])):
            for think in ((False,True) if not SEEDS else SEEDS):
                d=post("/v1/chat/completions",{"messages":[{"role":"user","content":q+" Reply with one Python code block only."}],**(dict(temperature=1.0,top_p=0.95,top_k=0,min_p=0,seed=think) if SEEDS else dict(temperature=0)),"max_tokens":6000 if think else 1200,"chat_template_kwargs":{"enable_thinking":bool(think)}}); c=d["choices"][0]; tm=d["timings"]
                R["code"].append(dict(name=name,think=think,text=c["message"].get("content") or "",reasoning=c["message"].get("reasoning_content"),finish=c.get("finish_reason"),n=tm["predicted_n"],tps=round(tm["predicted_per_second"],2))); say("CODE",name,"think" if think else "direct","tokens",tm["predicted_n"],c.get("finish_reason"),"tok/s",R["code"][-1]["tps"])
    if os.environ.get("IDLE_S"): say("IDLE start"); time.sleep(int(os.environ["IDLE_S"])); say("IDLE end")
    R["median_tps"]=st.median(x["tps"] for x in R["decode"] or R["code"]); say("REPLIES median",R["median_tps"])
    for tag,n in () if SEEDS else (("4K",120),("16K",420)):
        q=f"{fill(n)}\nThe passphrase is amber-falcon-1863.\n{fill(n)}\n\nWhat is the passphrase? Reply with the passphrase only."
        d=post("/v1/chat/completions",{"messages":[{"role":"user","content":q}],"temperature":0,"max_tokens":64,"cache_prompt":False,"chat_template_kwargs":{"enable_thinking":False}}); tm=d["timings"]; x=d["choices"][0]["message"].get("content") or ""
        R["prompts"].append(dict(tag=tag,n=tm["prompt_n"],tps=round(tm["prompt_per_second"],1),after=round(tm["predicted_per_second"],2),ok="amber-falcon-1863" in x,text=x)); say("PROMPT",tag,"tokens",tm["prompt_n"],"tok/s",R["prompts"][-1]["tps"],"found",R["prompts"][-1]["ok"])
except Exception as e: R["error"]=repr(e)[:400]; say("ERROR",R["error"]); rc=1
finally:
    json.dump(R,open(O+"/result.json","w"),indent=1)
    # the server runs under sudo's launcher: ask it to stop by its own port, never by a broad name
    subprocess.run(["pkill","-TERM","-f",f"^[^ ]*llama-server .*--port {cmd[cmd.index('--port')+1]}( |$)"])
    try: P.wait(30)
    except subprocess.TimeoutExpired: subprocess.run(["pkill","-KILL","-f",f"^[^ ]*llama-server .*--port {cmd[cmd.index('--port')+1]}( |$)"])
sys.exit(rc)
