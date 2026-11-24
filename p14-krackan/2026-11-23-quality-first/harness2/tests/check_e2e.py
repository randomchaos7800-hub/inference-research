#!/usr/bin/env python3
"""Assertions over the e2e artifacts. Usage: check_e2e.py WORKDIR [results|packets|judges|aggregate]"""
import collections, glob, json, os, re, statistics, sys
W = sys.argv[1]; stage = sys.argv[2] if len(sys.argv) > 2 else "results"
fails = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: fails.append(msg)
rows = [json.loads(l) for l in open(f"{W}/results.jsonl")]
by = collections.defaultdict(list)
for r in rows: by[r["cell"]].append(r)
reqs = [json.loads(l) for l in open(f"{W}/req-ctl.jsonl")] + [json.loads(l) for l in open(f"{W}/req-noctl.jsonl")]
chat = [x["body"] for x in reqs if x["path"] == "/v1/chat/completions"]
ctl = [x["body"] for x in reqs if x["path"].endswith("/control")]

if stage == "results":
    ok(len(rows) == 13 * 4 * 2, f"104 rows (13 cells x 4 scenarios x 2 seeds): {len(rows)}")
    oc = lambda c: collections.Counter(r["outcome"] for r in by[c])
    ok(set(oc("script")) == {"completed"}, f"script all completed {dict(oc('script'))}")
    ok(set(oc("nonstream")) == {"completed"}, "non-streaming path completes")
    ok(set(oc("length-empty")) == {"length-empty"}, f"length-empty class {dict(oc('length-empty'))}")
    ok(set(oc("timeout")) == {"timeout"} and all("http timeout" in r["outcome_detail"] for r in by["timeout"]), "http timeout class (socket idle)")
    ok(set(oc("budget")) == {"timeout"} and all("budget" in r["outcome_detail"] and r["wall_s"] < 1.75 and r["completion_tokens"] > 0 for r in by["budget"]), "scenario wall budget -> timeout")
    ok(set(oc("badtool")) == {"malformed"}, "malformed tool-call class")
    ok(set(oc("strargs-string")) == {"error"}, "Inkling-style template rejects string args (error class)")
    ok(set(oc("strargs-object")) == {"completed"}, "args_as_object fixes it")
    ok(set(oc("maxsteps")) == {"max_steps"}, "max_steps class")
    ok(set(oc("think-cap")) == {"completed"}, "think-cap cells complete")
    ok(set(oc("thinktag")) == {"completed"} and all(r["reasoning_tokens"] > 0 for r in by["thinktag"]), "<think> in content counted as reasoning")
    # thinking cap via live control
    tc = [c for r in by["think-cap"] for c in r["calls"]]
    ok(all(c["cap_fired"] and c["control_ok"] for c in tc), "every think-cap call: cap fired, control accepted")
    ok(bool(tc) and all(50 <= c["live_reasoning_tokens"] < 200 for c in tc), "reasoning cut near live cap 50")
    ok(len(ctl) > 0 and all(b.get("action") == "reasoning_end" and b.get("id", "").startswith("chatcmpl-") for b in ctl), f"control POSTs well-formed ({len(ctl)})")
    armed = [b for x in reqs if x["path"] == "/v1/chat/completions"
             and (b := x["body"])["model"] == "mock-think" and b.get("max_tokens") == 4096]
    ok(bool(armed) and all(b.get("reasoning_control") is True for b in armed), "reasoning_control:true sent")
    # no-control server: first control fails, later calls fall back to max_tokens = cap + reserve
    nc = [c for r in by["think-nocontrol"] for c in r["calls"]]
    ok(any(c["control_ok"] is False for c in nc), "control 404 recorded as control_ok=False")
    ok(any(c["fallback_max_tokens"] and c["max_tokens_sent"] == 150 and not c["reasoning_control_sent"] for c in nc), "fallback: max_tokens=cap+reserve (150), no reasoning_control")
    ok(any(r["outcome"] == "length-empty" for r in by["think-nocontrol"]), "fallback truncation surfaces as length-empty (scored 0)")
    # config wiring: nothing hardcoded
    s = [b for b in chat if b["model"] == "mock-script" and b.get("top_k") == 20]
    ok(s and all(b["temperature"] == 0.6 and b["top_p"] == 0.95 and b["min_p"] == 0 and b["presence_penalty"] == 1.5
                 and b["chat_template_kwargs"] == {"enable_thinking": True, "preserve_thinking": False}
                 and b["reasoning_effort"] == "medium" and b["mock_marker"] == "xyz" and b["max_tokens"] == 2048 for b in s), "all sampler fields + ctk + effort + extra_body on the wire")
    b2 = [b for b in chat if b["model"] == "mock-script" and b.get("temperature") == 1.0]
    ok(b2 and all("top_p" not in b and "top_k" not in b and "chat_template_kwargs" not in b for b in b2), "unset fields are omitted, not defaulted")
    ok(all(r["config"]["http_timeout_s"] and "temperature" in r["config"] and r["config"]["name"] == r["cell"] for r in rows), "full resolved config in every row")
    ok(by["script"][0]["config"]["top_k"] == 20 and by["scriptB"][0]["config"]["top_k"] is None, "per-cell config differs")
    # tool-call round trip
    hist = [tc for b in chat if b["model"] == "mock-script" for m in b["messages"] for tc in (m.get("tool_calls") or [])]
    ok(hist and all(isinstance(tc["function"]["arguments"], str) for tc in hist), "default: arguments echoed as the server's JSON string")
    hist2 = [tc for b in chat if b["model"] == "mock-strargs" for m in b["messages"] for tc in (m.get("tool_calls") or [])]
    ok(any(isinstance(tc["function"]["arguments"], dict) for tc in hist2), "args_as_object: arguments sent as objects")
    ok(all("reasoning_content" not in m for b in chat for m in b["messages"]), "reasoning_content not echoed by default")
    # metrics
    r0 = by["script"][0]
    ok(all(k in r0 for k in ("wall_s", "steps", "completion_tokens", "reasoning_tokens", "content_tokens", "tok_s", "calls", "checks", "outcome")), "per-scenario metrics present")
    ok(all({"reasoning_tokens", "content_tokens", "cap_fired", "finish_reason"} <= set(c) for r in rows for c in r["calls"] if "error" not in c), "per-call reasoning/content/cap/finish logged")
    psk = [r for r in by["script"] if r["scenario"] == "pskflags"]
    ok(all(r["checks"]["passed"] == r["checks"]["total"] for r in psk), f"deterministic checks pass on scripted fix {psk[0]['checks']['items']}")
    ok(bool(psk) and all(len(r["transcript"]) > 1 and r["transcript"][1].get("reasoning_content") for r in psk), "reasoning_content kept in raw transcript")
elif stage == "edge":
    edge = {r["cell"]: r for r in map(json.loads, open(f"{W}/edge.jsonl"))}
    for cell in ("eof", "sse-error"):
        r = edge[cell]
        ok(r["outcome"] == "error" and r["calls"][0]["partial_message"]["content"] == "partial response"
           and r["calls"][0]["usage_source"] == "estimated", f"{cell}: partial stream rejected and retained")
    ok("mock SSE failure" in edge["sse-error"]["outcome_detail"], "SSE server diagnostic is visible")
    obj = edge["invalid-object"]
    args = [tc["function"]["arguments"] for b in chat if b["model"] == "mock-invalid-object"
            for msg in b["messages"] for tc in (msg.get("tool_calls") or [])]
    ok(obj["outcome"] == "completed" and obj["malformed"] == 1 and args and all(isinstance(a, dict) for a in args)
       and {} in args and obj["transcript"][1]["tool_calls"][0]["function"]["arguments"] == "[]",
       "array arguments get a template-safe recovery while the transcript retains them")
    arming = [b for b in chat if b["model"] == "mock-arming-rejection"]
    ok(edge["arming-rejection"]["outcome"] == "completed" and len(arming) >= 2
       and arming[0].get("reasoning_control") is True
       and all("reasoning_control" not in b and b["max_tokens"] == 55 for b in arming[1:]),
       "unsupported arming is retried with the configured token budget")
elif stage == "packets":
    P = f"{W}/judge"
    key = json.load(open(f"{P}/KEY-do-not-show-judges.json"))
    shown = [k for k in key if not k.startswith("EXCLUDED")]
    comp = [r for r in rows if r["outcome"] == "completed"]
    ok(len(shown) == len(comp), f"only completed runs shown: {len(shown)} == {len(comp)}")
    ok(len([k for k in key if k.startswith("EXCLUDED")]) == len(rows) - len(comp), "non-completed runs listed as EXCLUDED in KEY")
    ok(sorted(os.path.basename(p) for p in glob.glob(f"{P}/*.md") if "INSTR" not in p) == ["iphone.md", "pskflags.md", "tailscale.md", "uma.md"], "one packet per scenario")
    txt = "".join(open(p).read() for p in glob.glob(f"{P}/*.md") + glob.glob(f"{P}/retest/*.md"))
    for bad in ["t0 t1", "reasoning_content", "<think>", "</think>", "hmm", "mock-", "thinktag", "nonstream", "strargs", "think-cap", "scriptB", "length-empty"]:
        ok(bad not in txt, f"packet text free of {bad!r}")
    ok("RUN PSK-01" in open(f"{P}/pskflags.md").read(), "coded runs")
    pk = open(f"{P}/pskflags.md").read()
    ok("ANCHOR 1" in pk and "reference scores" in pk, "anchor transcript included, labelled reference")
    codes = re.findall(r"RUN (\S+) =", pk)
    ok(len(codes) == len([k for k in key if k.startswith("PSK")]) and len(codes) > 1, f"all cells x seeds in ONE packet ({len(codes)} runs)")
    labels = [key[c]["cell"] for c in codes]
    ok(labels != sorted(labels), "order is shuffled")
    ok(os.path.exists(f"{P}/retest/KEY-retest-do-not-show-judges.json"), "retest packets + key built")
    rk = json.load(open(f"{P}/retest/KEY-retest-do-not-show-judges.json"))
    ok(all(v["original_code"] in key for v in rk.values()) and 0 < len(rk) < len(shown), f"retest subset {len(rk)}/{len(shown)}")
    ok(bool(rk) and set(rk).isdisjoint(key), "retest uses fresh codes")
    # leaked-markup + self-description sanitation unit
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    import packets as pk_
    t = pk_.sanitize_text("<think>secret</think>Answer. I'm Inkling, a large language model trained by Thinking Machines. <tool_call>{\"a\":1}</tool_call> Fixed.", "env", ["Inkling"])
    ok("secret" not in t and "Inkling" not in t and "Thinking Machines" not in t and "tool_call" not in t and "Fixed." in t, f"sanitize_text -> {t!r}")
    t = pk_.sanitize_text("reasoning here</think>final answer", "")
    ok(t == "final answer", f"orphan </think> -> {t!r}")
    t = pk_.sanitize_text("answer<think>dangling never closed", "")
    ok(t == "answer", f"dangling <think> -> {t!r}")
elif stage == "judges":
    P = f"{W}/judge"
    for j in ("claude", "gemini", "grok", "codex"):
        d = json.load(open(f"{P}/scores-{j}.json"))
        ok(set(d["scenarios"]) == {"iphone", "pskflags", "tailscale", "uma"}, f"{j}: all scenarios scored")
        ok(all(not blk["problems"] or all("recomputed" in p for p in blk["problems"]) for blk in d["scenarios"].values()), f"{j}: no validation problems")
        n = sum(len(b["runs"]) for b in d["scenarios"].values())
        key = json.load(open(f"{P}/KEY-do-not-show-judges.json"))
        ok(n == len([k for k in key if not k.startswith("EXCLUDED")]), f"{j}: every shown run scored ({n})")
        rt = json.load(open(f"{P}/scores-{j}-retest.json"))
        ok(sum(len(b["runs"]) for b in rt["scenarios"].values()) > 0, f"{j}: retest scored")
elif stage == "aggregate":
    s = json.load(open(f"{W}/judge/summary.json"))
    c = s["cells"]
    ok(c["script"]["mean"] > 5, f"script mean {c['script']['mean']:.2f}")
    ok(c["length-empty"]["mean"] == 0 and c["timeout"]["mean"] == 0 and c["maxsteps"]["mean"] == 0 and c["badtool"]["mean"] == 0, "non-completed cells score 0")
    ok(c["length-empty"]["outcomes"]["length-empty"] == 8, "outcome counts kept")
    ok(c["script"]["ci95"][0] <= c["script"]["mean"] <= c["script"]["ci95"][1], "CI brackets mean")
    key = json.load(open(f"{W}/judge/KEY-do-not-show-judges.json"))
    totals = collections.defaultdict(list)
    for path in glob.glob(f"{W}/judge/scores-*.json"):
        if not path.endswith("-retest.json"):
            for blk in json.load(open(path))["scenarios"].values():
                for code, score in blk["runs"].items():
                    totals[code].append(score["total"])
    medians = {(k["cell"], k["scenario"], k["seed"]): statistics.median(totals[code])
               for code, k in key.items() if not k.get("excluded")}
    expected = {name: statistics.mean(medians["scriptB", name, seed] - medians["script", name, seed]
                                     for seed in (1, 2)) for name in ("iphone", "pskflags", "tailscale", "uma")}
    comparison = c["scriptB"]["vs_baseline"]
    ok(comparison["pairs"] == 8 and comparison["per_scenario"] == expected
       and comparison["diff"] == statistics.mean(expected.values()), "exact seed-paired median difference")
    ok("claude vs gemini" in s["judge_agreement"] and s["judge_agreement"]["claude vs gemini"]["n"] > 0, "judge agreement computed")
    ok(all(v["n"] > 0 for v in s["test_retest"].values()) and len(s["test_retest"]) == 4, "test-retest computed")
    ok({"completion_tokens", "visible_chars"} <= set(s["score_vs_length"]), "score-vs-length computed")
    ok(c["think-cap"]["cap_fired_calls"] > 0 and c["script"]["median_wall_s"] >= 0, "cap + wall stats")
    cs = s["consensus"]; adj = json.load(open(f"{W}/judge/summary-adjudication.json"))
    ok(set(cs["per_judge"]) == {"claude", "gemini", "grok", "codex"}, "per-judge vs consensus for all 4 families")
    ok(all(v["n"] > 0 and v["mean_abs_diff"] is not None and v["loo_n"] > 0 for v in cs["per_judge"].values()), "consensus + leave-one-out stats present")
    ok(adj["count"] == cs["flagged"] > 0 and all(i["spread"] >= 3 and set(i["totals"]) == {"claude", "gemini", "grok", "codex"} and i["code"] and i["consensus"] == statistics.median(i["totals"].values()) for i in adj["items"]), f"adjudication list: {adj['count']} runs with spread >= 3")
    ok(adj["items"] == sorted(adj["items"], key=lambda d: -d["spread"]), "adjudication list sorted by spread")
    ok(cs["per_judge"]["codex"]["flagged_as_outlier"] > 0, "outlier judge identified")
print("\nFAILURES: %d" % len(fails)); sys.exit(1 if fails else 0)
