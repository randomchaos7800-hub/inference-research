import sys,pathlib
sys.path[:0]=['/home/dino/work/g0102/tok/terminal/tools','/home/dino/work/g0102/tok/terminal']
from strata_tokenizer import Tokenizer
t=Tokenizer.from_gguf('/home/dino/models/glimmer15/Muse-Glimmer-1.5-30B-GSQ-RCO-IQ2_XS.gguf'); I=pathlib.Path('/home/dino/work/g0102/ids')
def ids(f): return [int(x) for x in (I/f).read_text().strip().split(',')]
d=t.decode(ids('d0.ids')); print(repr(d)); q='Explain in a few paragraphs why'
h=d[:d.index('<|start|>user')]
src=pathlib.Path('/home/dino/work/g0102/longsrc.py').read_text()
P={'p0':'Explain in a few paragraphs how a lighthouse helps ships at night.','p1':'Write a short story about a dog who finds an old radio on the beach.',
'k0':'Write a Python class LRUCache with get and put in O(1), then show a short usage example.','k1':'Write a C function that reverses a singly linked list in place, with comments, and a small main() that tests it.',
'kl':'Here is a Python file:\n\n```python\n'+src+'\n```\n\nRewrite the function recommend() so the tiers come from a table instead of if statements. Keep the behaviour the same. Show the full new function and nothing else.'}
for k,v in P.items():
    x=t.encode(h+'<|start|>user<|message|>'+v+'<|eot|><|start|>assistant to=user<|message|>',parse_special=True); (I/f'{k}.ids').write_text(','.join(map(str,x))); print(k,len(x))
