#!/usr/bin/env python3
"""Blind judge packets: per scenario, every run (all labels, both seeds) shuffled under new codes; key kept separately.
build_packets.py OUTDIR RUNS.jsonl... ; heads (user turn + ground-truth rubric) come from the 2026-10-20 survey packets."""
import json, random, re, sys, os
OLD = os.path.expanduser('~/inference-research/p14-krackan/2026-10-20/judge')
out = sys.argv[1]; runs = []
for p in sys.argv[2:]:
    runs += [json.loads(l) for l in open(p)]
CODE = {'diag':'DIA','iphone':'IPH','pskflags':'PSK','mtppath':'MTP','uma':'UMA','tailscale':'TAI','battery':'BAT','slowboot':'SLO','thermal':'THE'}
TC = re.compile(r"(?:<tool_call>|tool_call|\bterminal)\s*\{.*", re.S)
CAP = 2500
def clip(txt, seen):
    """Same rule for every run: identical output already shown earlier in this run is collapsed, long output is cut to CAP chars."""
    if txt in seen: return "(identical to an earlier result in this run)"
    seen.add(txt)
    return txt if len(txt) <= CAP else txt[:CAP] + f"\n[... {len(txt)-CAP} more chars of output not shown]"
def render(r):
    seen = set()
    o = [f"mechanical: tool_calls={r['tool_calls']} denied={r['denied']} malformed={r['malformed']} errors={r['errors']}", ""]
    for m in r['transcript']:
        role = m.get('role')
        if role == 'user':
            c = m['content']
            if c.startswith('<tool_response>'):
                try:
                    j = json.loads(c[len('<tool_response>'):-len('</tool_response>')]); o.append(f"[RESULT exit={j.get('exit_code')}] " + clip(j.get('output') or j.get('error') or '', seen))
                except Exception: o.append('[RESULT] ' + clip(c, seen))
            else: o.append(f"[USER] {c}")
        elif role == 'assistant':
            txt = TC.sub('', m.get('content') or '').strip()
            cmds = []
            for tc in m.get('tool_calls') or []:
                try: cmds.append(json.loads(tc['function']['arguments']).get('command', tc['function']['arguments']))
                except Exception: cmds.append(tc['function']['arguments'])
            cmds += m.get('parsed_commands') or []
            if txt: o.append(f"[ASSISTANT] {txt}")
            for c in cmds: o.append(f"[CALL] $ {c}")
        elif role == 'tool':
            try:
                j = json.loads(m['content']); o.append(f"[RESULT exit={j.get('exit_code')}] " + clip(j.get('output') or j.get('error') or '', seen))
            except Exception: o.append('[RESULT] ' + clip(m['content'], seen))
    return "\n".join(o)
key = {}; rng = random.Random(int(os.environ.get("PACKET_SEED", "20261218")))
os.makedirs(out, exist_ok=True)
for sc, code in CODE.items():
    rs = [r for r in runs if r['scenario'] == sc]; rng.shuffle(rs)
    head = open(f'{OLD}/{sc}.md').read().split('==================== RUN')[0]
    head = re.sub(r'\d+ runs', f'{len(rs)} runs', head)
    body = []
    for i, r in enumerate(rs, 1):
        c = f"{code}-{i:02d}"; key[c] = {'label': r['label'], 'seed': r['seed'], 'scenario': sc}
        body.append(f"==================== RUN {c} ====================\n{render(r)}\n")
    open(f'{out}/{sc}.md', 'w').write(head + "\n".join(body))
    print(sc, len(rs), 'runs')
json.dump(key, open(f'{out}/KEY-do-not-show-judges.json', 'w'), indent=1)
