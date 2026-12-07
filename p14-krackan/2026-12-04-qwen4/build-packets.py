#!/usr/bin/env python3
"""Blind packets: per scenario, qwen-iq4 (prod, 2 seeds, Oct survey) + inkling-q4kxl (2 seeds), shuffled, new codes."""
import json, random, re, sys, os
OLD = os.path.expanduser('~/inference-research/p14-krackan/2026-10-20')
runs = []
for path in (OLD + '/raw/quality.jsonl', 'raw/quality-new.jsonl'):
    for l in open(path):
        r = json.loads(l)
        if r['label'] in ('qwen-iq4', 'q4-iq4nl-mtp', 'q36-iq4nl-mtp'): runs.append(r)
CODE = {'diag':'DIA','iphone':'IPH','pskflags':'PSK','mtppath':'MTP','uma':'UMA','tailscale':'TAI','battery':'BAT','slowboot':'SLO','thermal':'THE'}
def render(r):
    out = [f"mechanical: tool_calls={r['tool_calls']} denied={r['denied']} malformed={r['malformed']} leaked_text_calls={r['leaked_text_calls']} errors={r['errors']}", ""]
    for m in r['transcript']:
        role = m.get('role')
        if role == 'user': out.append(f"[USER] {m['content']}")
        elif role == 'assistant':
            for tc in m.get('tool_calls') or []:
                try: cmd = json.loads(tc['function']['arguments']).get('command', tc['function']['arguments'])
                except Exception: cmd = tc['function']['arguments']
                out.append(f"[CALL] $ {cmd}")
            if m.get('content'): out.append(m['content'])
        elif role == 'tool':
            c = m['content']
            try:
                j = json.loads(c); c = f"[RESULT exit={j.get('exit_code')}] " + (j.get('output') or j.get('error') or '')
            except Exception: c = '[RESULT] ' + c
            out.append(c)
    return "\n".join(out)
key = {}
rng = random.Random(20261204)
for sc, code in CODE.items():
    rs = [r for r in runs if r['scenario'] == sc]
    if len(rs) != 6: print('WARN', sc, len(rs), file=sys.stderr)
    rng.shuffle(rs)
    old = open(OLD + f'/judge/{sc}.md').read()
    head = old.split('==================== RUN')[0]
    head = re.sub(r'\d+ runs', f'{len(rs)} runs', head)
    body = []
    for i, r in enumerate(rs, 1):
        c = f"{code}-{i:02d}"; key[c] = {'label': r['label'], 'seed': r['seed']}
        body.append(f"==================== RUN {c} ====================\n{render(r)}\n")
    open(f'judge/{sc}.md', 'w').write(head + "\n".join(body))
json.dump(key, open('judge/KEY-do-not-show-judges.json', 'w'), indent=1)
print('built', len(key), 'runs')
