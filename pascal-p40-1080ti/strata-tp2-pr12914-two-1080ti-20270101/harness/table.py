import json,glob,statistics as st
g={'UD-IQ4_NL layer split':['ls1','ls2','ls3','ls4'],'UD-IQ4_NL TP2 default':['tpd1','tpd2'],'UD-IQ4_NL TP2 all, 1024':['tpf1','tpf2'],'UD-IQ4_NL TP2 all, 1024, cache 3200':['tpx1','tpx2'],
'IQ3_XXS layer split':['gls1','gls2'],'IQ3_XXS TP2 default':['gtd1'],'IQ3_XXS TP2 all, 1024':['gtf1','gtf2','gtf3'],'IQ3_XXS TP2 all, 1024, P2P':['gp2p'],'IQ3_XXS TP2 all, 2048':['gt2k']}
T=['code','prose','code-t1','read4k-1','read4k-2','read16k']
tot=bad=0
for k,a in g.items():
  R=[json.load(open(f'logs/result-{x}.json')) for x in a]
  for r in R:
    for u in r['runs']: tot+=1; bad+=not u['ok']
  v=lambda t,f:[u[f] for r in R for u in r['runs'] if u['k']==t]
  print(k,'|',' | '.join(f"{t} {'/'.join('%.0f'%x for x in v(t,'tg'))}" for t in T[:3]),'| W@4k','/'.join('%.0f'%x for t in T[3:5] for x in v(t,'tg')),'| R4k','/'.join('%.0f'%x for t in T[3:5] for x in v(t,'pp')),'| R16k','/'.join('%.0f'%x for x in v('read16k','pp')),'| start','/'.join('%.0f'%r['start_s'] for r in R))
print('requests',tot,'not ok',bad)
