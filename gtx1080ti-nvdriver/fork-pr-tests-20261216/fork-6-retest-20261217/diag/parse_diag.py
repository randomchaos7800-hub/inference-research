#!/usr/bin/env python3
"""Summarise REVIEW-ONLY diag notes (4c470fXX) from a cycle journal. Usage: parse_diag.py TAG-diag.txt"""
import sys, re, collections
names = {0x20: 'SEC2', 0x30: 'PMU', 0x50: 'NVDEC?'}
cards = collections.OrderedDict()
for line in open(sys.argv[1]):
    m = re.search(r'(\d{4}:\d\d:\d\d\.\d).*note 4c470f([0-9a-f]{2}) ([0-9a-f]{8})', line)
    if not m: continue
    card, code, val = m.group(1)[5:7], int(m.group(2), 16), int(m.group(3), 16)
    ev = cards.setdefault(card, [])
    grp, k = code & 0xf0, code & 0x0f
    if grp in names:
        if k == 0: ev.append({'kind': names[grp]})
        ev[-1][k] = val
    elif grp == 0x10:
        if k == 0: ev.append({'kind': 'LOAD-SEC2-PRE'})
        ev[-1][k] = val
    elif grp == 0x00:
        ev.append({'kind': 'STEP', 'step': {1: 'reset', 2: 'bind', 3: 'stage'}.get(k, k), 'rc': val})
    elif grp == 0x40:
        if k == 0: ev.append({'kind': 'AFTER-TEARDOWN'})
        ev[-1][k] = val
h = lambda d, k: ('%x' % d[k]) if k in d else '-'
def rc(v): return 0 if v == 0 else v - (1 << 32)
for card, ev in cards.items():
    print(f'card {card}:')
    for e in ev:
        k = e['kind']
        if k in ('SEC2', 'PMU', 'NVDEC?'):
            path = {0: 'hold+release', 1: 'skip@hold(RA clear)', 2: 'skip@release(RA clear)'}.get(e.get(8), 'base 1/0 (no RA check)')
            print(f"  reset {k:5} unload={h(e,0xd)} entry 3c0={h(e,0)} 3c4={h(e,1)} cpuctl={h(e,2)} dmactl={h(e,3)} | halt_sent={h(e,4)} 3c4_after_preamble={h(e,5)} | held_3c0={h(e,6)} 3c4_held={h(e,7)} | path={path} | end dmactl={h(e,9)} 3c4={h(e,0xa)} cpuctl={h(e,0xc)} rc={rc(e.get(0xb,0))}")
        elif k == 'LOAD-SEC2-PRE':
            print(f"  LOAD SEC2 before reset: 3c0={h(e,0)} 3c4={h(e,1)} cpuctl={h(e,2)} dmactl={h(e,3)}")
        elif k == 'STEP':
            print(f"  step {e['step']} rc={rc(e['rc'])}")
        else:
            print(f"  AFTER TEARDOWN: SEC2 3c0={h(e,0)} 3c4={h(e,1)} cpuctl={h(e,2)} dmactl={h(e,3)} | PMU 3c0={h(e,4)} 3c4={h(e,5)} cpuctl={h(e,6)} | PMC_ENABLE={h(e,7)}")
