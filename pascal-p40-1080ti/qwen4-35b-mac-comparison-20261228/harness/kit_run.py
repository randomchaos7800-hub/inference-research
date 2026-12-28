"""start the server, run the shareable mac_bench.py against it, stop the server. usage: kit_run.py OUTDIR T0FILE BUDGET_S -- server command..."""
import json,os,subprocess,sys,time,urllib.request
O,T0,B=sys.argv[1],float(open(sys.argv[2]).read()),float(sys.argv[3]); cmd=sys.argv[5:]; port=cmd[cmd.index("--port")+1]; U=f"http://127.0.0.1:{port}"
say=lambda *a: print(time.strftime("%T"),*a,flush=True)
json.dump(cmd,open(O+"/server-cmd.json","w")); P=subprocess.Popen(cmd,stdout=open(O+"/server.log","w"),stderr=subprocess.STDOUT,start_new_session=True); rc=1
try:
    t=time.time()
    while True:
        if P.poll() is not None: raise RuntimeError(f"server exited {P.returncode} while loading")
        if T0+B-time.time()<60: raise RuntimeError("no time left while loading")
        try:
            if urllib.request.urlopen(U+"/health",timeout=3).status==200: break
        except OSError: pass
        time.sleep(1)
    say("READY load_s",round(time.time()-t,1))
    rc=subprocess.run([sys.executable,os.path.abspath("mac_bench.py"),"--url",U,"--name","Tesla P40 "+os.path.basename(O)],cwd=O,timeout=T0+B-time.time()).returncode
except Exception as e: say("ERROR",repr(e)[:300])
finally:
    pat=f"^[^ ]*llama-server .*--port {port}( |$)"; subprocess.run(["pkill","-TERM","-f",pat])
    try: P.wait(30)
    except subprocess.TimeoutExpired: subprocess.run(["pkill","-KILL","-f",pat])
sys.exit(rc)
