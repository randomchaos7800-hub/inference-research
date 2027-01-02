import json,sys,os,time
for f in sorted(sys.argv[1:],key=os.path.getmtime):
    j=json.load(open(f)); r={x["k"]:x for x in j["runs"]}
    d=round(os.path.getmtime(f)-time.mktime(time.strptime(j["started"],"%Y-%m-%d %H:%M:%S")))
    print(j["tag"],"dur",d,"up",j.get("start_s"),j.get("file","?")[:8],"pf",j.get("prefill"),j["status"][:50],"|"," ".join(k+":"+str(r[k]["pp"] if k.startswith("read") else r[k]["tg"]) for k in r if k in("code","prose","read4k-1","read4k-2","read16k")),"ok",sum(bool(x["ok"]) for x in j["runs"]),"/",len(j["runs"]),{k.replace("STRATA_",""):v for k,v in j["env"].items()})
