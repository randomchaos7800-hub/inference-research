"""token files for the #12173 test: slices of a text corpus for scoring and speed, chat questions for answers. Run on the bench, CPU only."""
import json,sys,os
sys.path.insert(0,"/home/dino/engines/strata-w0"); sys.argv=["x"]
import nemo_bench_draft as B
c=B.enc(open("/home/dino/work/nano-ctx/runs/corpus.txt").read()[:900000]); print("corpus tokens",len(c))
g=[dict(id=f"s{i}",ids=[1]+c[20000*i:20000*i+1023]) for i in range(1,7)]+[dict(id="long",ids=[1]+c[150000:154095])]
json.dump(g,open("golden.json","w")); print("golden positions",sum(len(x["ids"]) for x in g))
json.dump([dict(id="b",ids=[1]+c[60000:76383])],open("bench.json","w"))
Q=["Explain how a bicycle stays upright. Write several paragraphs.","Write a Python class for a bank account with deposit, withdraw, transfer and a transaction history. Output code only.","How many minutes are between 14:35 and 17:10?","Write a polite letter to a landlord asking for a broken heater to be repaired."]
fill="\n".join(f"Shelf {i} holds {i*7%50+3} blue jars and {i*3%40+2} red jars." for i in range(1,121))
Q.append(f"{fill}\nThe passphrase is amber-falcon-1863.\n{fill}\n\nWhat is the passphrase? Reply with the passphrase only.")
p=[dict(id=n,ids=B.chat_v15(q)) for n,q in zip(("bicycle","code","minutes","letter","needle"),Q)]; json.dump(p,open("gen.json","w")); print([len(x["ids"]) for x in p])
