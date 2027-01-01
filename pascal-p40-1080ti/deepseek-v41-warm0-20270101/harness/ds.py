#!/usr/bin/env python3
"""ds.py OUT KIND STEPS N [engine args] : DeepSeek V4.1 on one card through the 12-22 harness (bench.py), card set by CARD=41|0b, env by DSV41_ENV."""
import runpy,sys,os,re
B='/home/dino/engines/strata-0239-dsv41'; card=os.environ.get('CARD','41'); node={'41':'2','0b':'1'}[card]; bdf={'41':'0000:41:00.0','0b':'0000:0b:00.0'}[card]
src=open(B+'/harness/bench.py').read()
src=src.replace('"0=/dev/nvidia-rs-rmapi-gpu0", "--bdf", "0=0000:01:00.0"',f'"{node}=/dev/nvidia-rs-rmapi-gpu{node}", "--bdf", "{node}={bdf}"')
assert bdf in src
hw={os.path.realpath(f'/sys/class/hwmon/{h}/device').split('/')[-1]:h for h in os.listdir('/sys/class/hwmon')}[bdf].replace('hwmon','')
src=src.replace('(("t0", 2), ("t1", 3))',f'(("t0", {hw}),)').replace('r[k] = 0\n            agg','r[k] = 0\n            r["t1"] = 0\n            agg')
src=src.replace('time.time() - t0 > 300: raise TimeoutError("HANG: no first token 300 s','time.time() - t0 > 120: raise TimeoutError("HANG: no first token 120 s')
src=src.replace('if __name__ == "__main__": sys.exit(main())','')
G={'__name__':'dsbench'}; exec(compile(src,'bench41.py','exec'),G)
sys.argv[0]='bench41.py'; sys.exit(G['main']())
