#!/usr/bin/env python3
"""Summarise runs/*.json into markdown tables (+ parity vs llama.cpp ref and vs the 12-17 hand port)."""
import json, sys, statistics as S, glob, os
R = sys.argv[1]; REFD = sys.argv[2]   # runs dir ; dir with ref_llama_20261217.json and hand_port_20261217.json
ref = {p["name"]: p for p in json.load(open(f"{REFD}/ref_llama_20261217.json"))["prompts"]}
hand = {p["name"]: p for p in json.load(open(f"{REFD}/hand_port_20261217.json"))["prompts"]}
def lcp(a, b):
    n = 0
    for x, y in zip(a, b):
        if x != y: break
        n += 1
    return n
def agree(a, b):  # position-wise agreement over the shorter length
    m = min(len(a), len(b)); return sum(1 for i in range(m) if a[i] == b[i]), m
out = []
order = ["compact", "compact-dmtp5", "ultra", "ultra-dmtp5", "compact-dmtp5-spec1", "ultra-dmtp5-spec1", "compact-spec1", "compact-cpu7", "compact-cpu7-full", "ultra-cpu7", "compact-cpu4", "compact-cpu6", "compact-cpu8"]
res = {t: json.load(open(f"{R}/{t}.json")) for t in order if os.path.exists(f"{R}/{t}.json")}
out.append("### Decode / prefill / TTFT (medians; spread = (max-min)/mean)\n")
out.append("| Config | load s | decode empty ctx tok/s (n) | spread | TTFT s (short) | prefill 2441 tok/s | decode @2441 cached tok/s | 32K prefill tok/s | 32K decode tok/s | 32K needle | VRAM hit (decode) |")
out.append("|---|---|---|---|---|---|---|---|---|---|---|")
for t, r in res.items():
    e = [x["tg_tps"] for x in r.get("nauta_empty", [])]
    d = r.get("depth3000", {}); dd = [x["tg_tps"] for x in d.get("cached_decode", [])]
    f = r.get("fill32k", {})
    sp = lambda xs: f"{(max(xs)-min(xs))/S.mean(xs)*100:.1f}%" if xs else "-"
    hr = [x["hit_rate"] for x in r.get("nauta_empty", []) if x.get("hit_rate") is not None]
    out.append(f"| {t} | {r.get('load_s')} | **{S.median(e):.2f}** ({', '.join(f'{x:.2f}' for x in e)}) | {sp(e)} | {S.median([x['ttft_s'] for x in r['nauta_empty']]):.2f} | "
               f"{d.get('prefill',{}).get('pp_tps')} | {(f'{S.median(dd):.2f} (' + ', '.join(f'{x:.2f}' for x in dd) + ')') if dd else '-'} | {f.get('pp_tps', '-')} | {(str(f['tg_tps']) + ' (' + str(f['gen']) + ' tok)') if f else '-'} | {('pass' if f.get('passed') else 'FAIL') if f else 'not run'} | {hr[-1] if hr else '-'} |")
out.append("\n### Greedy parity (token-position agreement; prefix = exact leading match)\n")
out.append("| Config | prompt | official gen | vs llama.cpp ref: prefix / positionwise | vs 12-17 hand port: prefix / positionwise | note |")
out.append("|---|---|---|---|---|---|")
for t, r in res.items():
    for p in r.get("parity", []):
        n = p["name"]; tk = p["toks"]
        l = ref[n]["tokens"]; l = l[:-1] if l and l[-1] == 2 else l
        h = hand[n]["tokens"]
        a1, m1 = agree(tk, l); a2, m2 = agree(tk, h)
        out.append(f"| {t} | {n} | {len(tk)} ({p['finish']}) | {lcp(tk,l)}/{min(len(tk),len(l))} · {a1}/{m1} | {lcp(tk,h)}/{min(len(tk),len(h))} · {a2}/{m2} | prompt_len {p['prompt_len']} |")
if "compact" in res and "compact-dmtp5" in res:
    for k in ("compact", "ultra"):
        if k in res and k + "-dmtp5" in res:
            same = [a["toks"] == b["toks"] for a, b in zip(res[k]["parity"], res[k + "-dmtp5"]["parity"])]
            out.append(f"\n{k}: drafter on vs off greedy token-identical on {sum(same)}/{len(same)} parity prompts")
out.append("\n### Temperatures / clocks (GPU0 = engine card, GPU1 = idle second card; hwmon, 2 s samples while the engine ran)\n")
out.append("| Config | GPU0 temp C max / mean | GPU0 gpc MHz med | GPU0 mem MHz med | GPU0 power W mean | GPU1 temp C max | VRAM after load (nvidia-smi) |")
out.append("|---|---|---|---|---|---|---|")
for t, r in res.items():
    rows = r["samples"]; g = lambda k: [x[k] for x in rows if x.get(k) is not None]
    t0 = g("g0_temp_mC"); t1 = g("g1_temp_mC"); pw = g("g0_power_uW")
    out.append(f"| {t} | {max(t0)/1000:.0f} / {S.mean(t0)/1000:.0f} | {S.median(g('g0_gpc_mhz')):.0f} | {S.median(g('g0_mem_mhz')):.0f} | {S.mean(pw)/1e6:.0f} | {max(t1)/1000:.0f} | {r['smi_after_load'].replace(chr(10),' ; ')} |")
print("\n".join(out))
