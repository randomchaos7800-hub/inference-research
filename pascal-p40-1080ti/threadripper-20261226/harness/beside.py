"""My Qwen4 server on the spare card (die 1) beside the real production server on 0a (die 0). Alternates quiet and busy 30 s phases; the busy load on production is sent from another machine. Logs clocks and temperatures."""
import importlib.util, json, os, statistics as st, sys, threading, time
W="/home/dino/engines/strata-w0"; out=f"{W}/runs/tr-beside-production"; os.makedirs(out,exist_ok=True)
s=importlib.util.spec_from_file_location("b",f"{W}/q4_bench_tr.py"); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
m.LAUNCH=["taskset","-c","6-11,18-23"]+m.LAUNCH; tok=m.load_tok(); rows=[]; stop=False
def rd(p):
    try: return int(open(p).read())
    except Exception: return None
def mon():
    while not stop:
        f=[rd(f"/sys/devices/system/cpu/cpu{c}/cpufreq/scaling_cur_freq") for c in range(12)]
        rows.append(dict(t=round(time.time(),1),prod=[rd(f"/sys/class/hwmon/hwmon1/{k}") for k in ("temp1_input","gpc_clock_mhz","gpu_util_pct","power1_average")],spare=[rd(f"/sys/class/hwmon/hwmon3/{k}") for k in ("temp1_input","gpc_clock_mhz","gpu_util_pct","power1_average")],cpu=[rd("/sys/class/hwmon/hwmon4/temp1_input"),rd("/sys/class/hwmon/hwmon5/temp1_input")],mhz=[x//1000 for x in f if x])); time.sleep(1)
threading.Thread(target=mon,daemon=True).start(); e=m.Eng(m.COMMON+["--gpu","0","--mtp",m.MTP,"--host-core","last","--pool-workers","5","--pool-cores","6,7,8,9,10"],f"{out}/engine.log"); R=[]
try:
    e.wait_ready(150); e.gen(m.chat(tok,"Say hello.","w","high")[0],16,tmo=60); k=0
    print("READY",flush=True); t0=time.time()
    while time.time()-t0<float(sys.argv[1]):
        a=time.time(); ids,_=m.chat(tok,m.DECODE_USERS[k%5],f"bes-{k}","high"); t,d=e.gen(ids,256,tmo=120); x=tok.decode(t)
        q=[r["prod"][2] or 0 for r in rows if r["t"]>=a]; R.append(dict(d,at=a,end=time.time(),prod_util=sum(q)/max(1,len(q)),ok=m.judge(x)[0],text=x)); k+=1
        l=rows[-1]; print(time.strftime("%T"),d["tg_tps"],"prod_util",round(R[-1]["prod_util"]),"spare",l["spare"][:2],"prod",l["prod"][:2],"cpu",l["cpu"],"mhz",min(l["mhz"]),max(l["mhz"]),R[-1]["ok"],flush=True)
finally:
    stop=True; e.close(); json.dump(dict(runs=R,mon=rows),open(f"{out}/result.json","w"))
