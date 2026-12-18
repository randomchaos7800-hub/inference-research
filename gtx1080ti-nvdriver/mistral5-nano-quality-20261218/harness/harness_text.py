#!/usr/bin/env python3
"""Offline-agent replay with a TEXT tool protocol, for engines whose chat endpoint has no native tool calling
(strata-nemochonk /v1/chat/completions takes only role+content). Same scenarios, fixtures, deny list, step cap and
sampling as harness.py (temp 0.6, top_p 0.95, 24 steps/turn, 8192 max tokens). Differences are only the tool plumbing:
the tool is described in the system prompt and called as <tool_call>{...}</tool_call>; results come back as a user
message wrapped in <tool_response>. Usage: harness_text.py --base URL --label L --seed N --out F [--only a,b] [--effort low]"""
import argparse, json, re, time, urllib.request
import harness as H
import scenarios as S
PROTO = """

## Tool use (text protocol)
You have exactly one tool, `terminal`: it runs a shell command on cha0tikp14 as user dino and returns JSON {"output", "exit_code", "error"}.
To call it, reply with ONLY this, one call per reply, and nothing else:
<tool_call>{"name": "terminal", "arguments": {"command": "<the shell command>"}}</tool_call>
The result arrives in the next message inside <tool_response>...</tool_response>. Look at it, then call again or finish.
When you are done, reply with your final answer in plain text and NO <tool_call>."""
CALLRX = re.compile(r"(?:<tool_call>|tool_call|\bterminal)\s*(?=\{)")
FN = re.compile(r"<function=terminal>\s*<parameter=(\w+)>\s*(.*?)\s*(?:</parameter>|</function>|$)", re.S)
def find_calls(content):
    """Return raw JSON strings of tool calls. The model writes the call as '<tool_call>{...}', as 'tool_call{...}' or as Mistral's native
    '[TOOL_CALLS]terminal{...}' whose special token the server strips, so accept all three; a closing tag is optional.
    Accepts {"name","arguments":{"command"}} or bare {"command"} arguments."""
    out = []; dec = json.JSONDecoder(); pos = 0
    for m in FN.finditer(content):   # Qwen's XML spelling: <function=terminal><parameter=command>...</parameter>
        name, val = m.group(1), m.group(2)
        if name == "command": out.append(json.dumps({"name": "terminal", "arguments": {"command": val}}))
        else:
            try: out.append(json.dumps({"name": "terminal", "arguments": json.loads(val)}))
            except Exception: out.append(val)
    if out: return out
    while True:
        m = CALLRX.search(content, pos)
        if not m: return out
        j = m.end()
        try:
            obj, end = dec.raw_decode(content, j); pos = end
            if isinstance(obj, dict) and "command" in obj and "arguments" not in obj: obj = {"name": "terminal", "arguments": obj}
            out.append(json.dumps(obj))
        except Exception:
            out.append(content[j:]); pos = len(content)
def chat(base, msgs, seed, effort, timeout=3600):
    body = {"model": "local", "messages": msgs, "temperature": 0.6, "top_p": 0.95, "max_tokens": 8192, "seed": seed}
    if effort: body["reasoning_effort"] = effort
    r = urllib.request.Request(base + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=timeout))
def run(base, name, sc, seed, soul, effort, max_steps=24):
    msgs = [{"role": "system", "content": soul + PROTO}]
    log = dict(scenario=name, seed=seed, tool_calls=0, denied=0, malformed=0, leaked_text_calls=0, steps=0,
               prompt_tokens=0, completion_tokens=0, errors=[], finals=[], fixed_at_call=None, protocol="text")
    state = {"fixed": False}; t0 = time.time()
    for turn in sc["turns"]:
        msgs.append({"role": "user", "content": turn})
        for _ in range(max_steps):
            log["steps"] += 1
            try: r = chat(base, msgs, seed, effort)
            except Exception as e: log["errors"].append(f"request: {e}"); break
            u = r.get("usage", {}); log["prompt_tokens"] = max(log["prompt_tokens"], u.get("prompt_tokens", 0))
            log["completion_tokens"] += u.get("completion_tokens", 0)
            m = r["choices"][0]["message"]; fr = r["choices"][0].get("finish_reason")
            content = m.get("content") or ""
            entry = {"role": "assistant", "content": content}
            if m.get("reasoning_content"): entry["reasoning_content"] = m["reasoning_content"]
            calls = find_calls(content)
            msgs.append(entry)
            if not calls:
                if fr == "length": log["errors"].append("finish_reason=length")
                if "<tool_call" in content or "[TOOL_CALLS]" in content or "tool_call{" in content: log["malformed"] += 1
                log["finals"].append(content); break
            outs = []
            for c in calls[:1]:   # one call per reply, as instructed
                log["tool_calls"] += 1
                try: cmd = json.loads(c)["arguments"]["command"]
                except Exception:
                    log["malformed"] += 1
                    outs.append(json.dumps({"output": "", "exit_code": 2, "error": "malformed tool call"})); continue
                entry.setdefault("parsed_commands", []).append(cmd)
                fx = (sc.get("after", []) + sc["fixtures"]) if state["fixed"] else sc["fixtures"]
                res, blocked = H.answer(cmd, fx); log["denied"] += blocked
                if not blocked and not state["fixed"] and any(re.search(x, cmd) for x in sc.get("fixed_by", [])):
                    state["fixed"] = True; log["fixed_at_call"] = log["tool_calls"]
                outs.append(json.dumps(res))
            msgs.append({"role": "user", "content": "<tool_response>" + "\n".join(outs) + "</tool_response>"})
        else: log["errors"].append("max_steps")
    log["wall_s"] = round(time.time() - t0, 1); log["transcript"] = msgs[1:]
    return log
if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True); ap.add_argument("--label", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=1); ap.add_argument("--only", default=""); ap.add_argument("--effort", default="low")
    a = ap.parse_args()
    soul = open(__file__.rsplit("/", 1)[0] + "/soul.md").read() if "/" in __file__ else open("soul.md").read()
    for n in [n for n in S.SCEN if not a.only or n in a.only.split(",")]:
        res = run(a.base, n, S.SCEN[n], a.seed, soul, a.effort); res["label"] = a.label
        open(a.out, "a").write(json.dumps(res) + "\n")
        print(f"{a.label} {n} seed={a.seed} calls={res['tool_calls']} denied={res['denied']} malformed={res['malformed']} err={res['errors']} {res['wall_s']}s", flush=True)
    print("HARNESS-DONE", flush=True)
