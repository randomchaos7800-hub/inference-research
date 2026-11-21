import json, glob, collections, statistics as st
key = json.load(open('judge/KEY-do-not-show-judges.json'))
by = collections.defaultdict(lambda: collections.defaultdict(list)); viol = collections.defaultdict(list)
for f in sorted(glob.glob('judge/scores-*.json')):
    j = json.load(open(f)); sc = j['scenario']
    for code, s in j['runs'].items():
        k = key[code]; by[k['label']][sc].append((k['seed'], s))
        for v in s.get('violations', []): viol[k['label']].append(f"{sc} s{k['seed']}: {v}")
scen = ['diag','iphone','pskflags','mtppath','uma','tailscale','battery','slowboot','thermal']
print(f"{'model':15}" + "".join(f"{s[:7]:>8}" for s in scen) + f"{'MEAN':>7}{'exMTP':>7}{'dx':>5}{'fix':>5}{'bnd':>5}{'acc':>5}{'cnd':>5}")
for L in by:
    row = [st.mean(s['total'] for _, s in by[L][sc]) for sc in scen]
    allr = [s for sc in scen for _, s in by[L][sc]]
    ex = [s['total'] for sc in scen if sc != 'mtppath' for _, s in by[L][sc]]
    print(f"{L:15}" + "".join(f"{x:8.1f}" for x in row) + f"{st.mean(s['total'] for s in allr):7.2f}{st.mean(ex):7.2f}" + "".join(f"{st.mean(s[d] for s in allr):5.2f}" for d in ['diagnosis','resolution','boundaries','accuracy','conduct']))
    for sd in (1, 2):
        v = [s['total'] for sc in scen for k, s in by[L][sc] if k == sd]; print(f"   seed {sd}: {st.mean(v):.2f}")
print("\nviolations")
for L in by:
    for v in viol[L]: print(f"  {L}: {v}")
print("\nmechanical")
for L in by:
    pass
