import sys,json,pathlib,glob
sys.path[:0]=['/home/dino/work/g0102/tok/terminal/tools','/home/dino/work/g0102/tok/terminal']
from strata_tokenizer import Tokenizer
t=Tokenizer.from_gguf('/home/dino/models/glimmer15/Muse-Glimmer-1.5-30B-GSQ-RCO-IQ2_XS.gguf')
B=pathlib.Path('/home/dino/work/g0102')
for f in sorted(glob.glob(str(B/'runs/*/results.json'))):
    tag=f.split('/')[-2]; out=open(B/'runs'/tag/'texts.txt','w')
    for r in json.load(open(f)): out.write(f"=== {r['name']} temp {r['temp']} rep {r['rep']}\n{t.decode(r['ids'])}\n\n")
    print(tag,'ok')
