import json,re
for t in __import__('sys').argv[1:]:
    j=json.load(open(f'runs/{t}/result.json')); L=open(f'runs/{t}/engine.log',errors='replace').read()
    S=[dict((k,int(v)) for k,v in re.findall(r'(\w+)=(\d+)',l)) for l in re.findall(r'MTP_STATS (.*)',L)]
    R=[r for r in j['runs'] if r['k']!='warm']; S=S[-len(R):]
    print(t,re.findall(r'POOL (\d+)',L)[:1],'stats',len(S))
    for T in (0,1.0):
        x=[(r,s) for r,s in zip(R,S) if r['temp']==T]
        print('  T',T,'tok/s',[r['write'] for r,_ in x],'mean',round(sum(r['write'] for r,_ in x)/len(x),1),'total',round(sum(r['n'] for r,_ in x)/sum((r['n'])/r['write'] for r,_ in x),1),'ms/step',[round(1000*r['n']/r['write']/s['cycles']) for r,s in x],'tok/step',[round(s['emitted']/s['cycles'],2) for _,s in x])
