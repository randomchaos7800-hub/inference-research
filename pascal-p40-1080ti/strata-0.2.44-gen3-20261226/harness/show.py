import json,glob,os,sys,statistics as S
for d in sorted(glob.glob("/home/dino/engines/strata-t26/runs/*/result.json"),key=os.path.getmtime):
    r=json.load(open(d)); n=r["name"]
    if sys.argv[1:] and not any(a in n for a in sys.argv[1:]): continue
    dec=[x["tg_tps"] for x in r["runs"] if x["name"].startswith("decode")]
    print(n,"dec",round(S.median(dec),2) if dec else None,"|"," ".join(f"{x['name']}:pp{x.get('pp_tps')}/tg{x.get('tg_tps')}{'' if x.get('ok') in (None,True) else '/MISS'}{'' if x.get('acc') is None else '/acc%s-%s'%(x['acc'],x['off'])}" for x in r["runs"] if not x["name"].startswith("decode")),"| maxT",max((int(m["g0"][2] or 0)//1000 for m in r["mon"]),default=0),"err",r["error"])
