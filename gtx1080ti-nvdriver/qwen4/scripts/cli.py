import json,sys,urllib.request,time,glob,threading
def hw():
    for h in glob.glob('/sys/class/hwmon/hwmon*'):
        if open(h+'/name').read().strip()=='nvdriver': return h
H=hw()
def rd(f):
    try: return int(open(H+'/'+f).read().split()[0])
    except Exception: return -1
samples=[]
stop=False
def samp():
    while not stop:
        samples.append((rd('gpc_clock_mhz'),rd('mem_clock_mhz'),rd('temp1_input'),rd('power1_average')));time.sleep(0.5)
def post(prompt,n):
    body=json.dumps({"prompt":prompt,"n_predict":n,"cache_prompt":False,"temperature":0,"seed":1}).encode()
    r=urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8099/completion",body,{"Content-Type":"application/json"}),timeout=240)
    return json.load(r)
short="Write a short paragraph explaining what a GPU driver does."
filler=" ".join(f"Section {i}: The quick brown fox number {i} jumps over lazy dog {i*7} while the committee reviews budget item {i*13} and notes weather in city {i%17}." for i in range(1,112))
long_=filler+"\n\nSummarize the text above in one sentence."
mode=sys.argv[1]; n=int(sys.argv[2]); reps=int(sys.argv[3])
p={"short":short,"long":long_}[mode]
t=threading.Thread(target=samp,daemon=True);t.start()
for i in range(reps):
    r=post(p,n);tm=r["timings"]
    out=r.get("content","").replace("\n"," ")[:80]
    print(f"{mode} run{i+1}: prompt_n={tm['prompt_n']} pp={tm['prompt_per_second']:.1f} t/s  gen_n={tm['predicted_n']} tg={tm['predicted_per_second']:.2f} t/s draft_n={tm.get('draft_n')} acc={tm.get('draft_n_accepted')}")
stop=True;t.join()
if samples:
    import statistics as s
    print("clocks gpc max/med=%d/%d mem max=%d temp max=%.1fC power max/med=%.0f/%.0f W"%(max(x[0] for x in samples),s.median(x[0] for x in samples),max(x[1] for x in samples),max(x[2] for x in samples)/(1000 if max(x[2] for x in samples)>1000 else 1),max(x[3] for x in samples)/1e6,s.median(x[3] for x in samples)/1e6))
print("last out:",out)
