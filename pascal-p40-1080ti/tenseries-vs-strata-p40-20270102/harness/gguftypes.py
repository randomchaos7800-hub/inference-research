import sys,re,collections
src=open("cmpgguf.py").read().split("A,ma,pa=")[0]; exec(src)
T,m,p=load(sys.argv[1]); c=collections.defaultdict(list)
for n,(t,d,o) in T.items(): c[t].append((re.sub(r"\d+","N",n),d))
for t in sorted(c): print(t,len(c[t]),sorted(collections.Counter(x[0] for x in c[t]).items(),key=lambda x:-x[1])[:12])
