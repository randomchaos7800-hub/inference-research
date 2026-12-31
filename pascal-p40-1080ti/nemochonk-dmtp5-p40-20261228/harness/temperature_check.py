import json,urllib.request,time
def go(temp,p):
    b={"model":"big","messages":[{"role":"user","content":p}],"max_tokens":250,"stream":False}
    if temp is not None: b["temperature"]=temp
    r=urllib.request.Request("http://localhost:8010/v1/chat/completions",json.dumps(b).encode(),{"Content-Type":"application/json","X-Client":"strata-lane"})
    t=time.time(); d=json.load(urllib.request.urlopen(r,timeout=120))
    tm=d.get("timings",{}); print("temp",temp,"tokens",d["usage"]["completion_tokens"],"tok/s",round(tm.get("predicted_per_second",0),1),"draft",tm.get("draft_n"),tm.get("draft_n_accepted"),"wall",round(time.time()-t,1),flush=True)
P=["Write a Python function that merges two sorted lists, with test cases and a short explanation.","Explain how tides work, in about 200 words."]
for t in (0,None,None,0):
    for p in P: go(t,p)
