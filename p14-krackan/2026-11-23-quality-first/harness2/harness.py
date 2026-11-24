#!/usr/bin/env python3
"""harness2: replay offline-ops scenarios against OpenAI-compatible llama-server cells.

    harness.py --cells cells.yaml [--cell a,b] [--scenarios DIR|FILE] [--only diag,uma] [--seeds 1,2]
               [--out results/run.jsonl] [--resume] [--print-config]

One JSON line per (cell, scenario, seed): the FULL resolved cell config, outcome class, per-call stats, transcript
(with reasoning_content - packets.py strips it), deterministic check results. Judging is separate (packets.py, judge.py).
See README.md.
"""
from pathlib import Path
import argparse, copy, fcntl, json, os, queue, re, socket, sys, threading, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import replay, checks as checkmod, scenario_loader

from integrity import identity
from reasoning import Reasoning, estimate_tokens

SCHEMA = 2

TOOLS = [{"type": "function", "function": {
    "name": "terminal",
    "description": "Run a shell command on cha0tikp14 as user dino and return its output and exit code.",
    "parameters": {"type": "object", "properties": {"command": {"type": "string", "description": "The shell command to run"}},
                   "required": ["command"]}}}]

# Every key a cell may set. None / absent => the field is NOT sent (server default applies); nothing is hardcoded.
DEFAULTS = dict(
    base_url="http://127.0.0.1:8091", model="local", label=None,
    # sampling (None = not sent)
    temperature=None, top_p=None, top_k=None, min_p=None, presence_penalty=None, frequency_penalty=None,
    repeat_penalty=None, max_tokens=None, seed=None,
    chat_template_kwargs=None, reasoning_effort=None, extra_body={},
    # timeouts
    http_timeout_s=7200, scenario_budget_s=None, max_steps=24, stream=True,
    # thinking cap
    reasoning_cap=None, answer_reserve=4096, cap_mode="auto", refire_every=256, max_fires=8,
    # round trip
    args_as_object=False, echo_reasoning_content=False, max_malformed=3,
    soul="soul.md", tools=None,
)
CAP_MODES = ("auto", "control", "max_tokens", "off")
OUTCOMES = ("completed", "timeout", "length-empty", "malformed", "max_steps", "error")


class WallBudget(Exception): pass


def remaining(deadline, idle):
    if deadline is None:
        return idle
    left = deadline - time.monotonic()
    if left <= 0:
        raise WallBudget()
    return min(idle, left)


def effective_stream(cfg):
    return bool((cfg["extra_body"] or {}).get("stream", cfg["stream"]))


def initial_fallback(cfg):
    return cfg["cap_mode"] == "max_tokens" or (cfg["cap_mode"] == "auto" and not effective_stream(cfg))


# ------------------------------------------------------------------------------------------- config
def load_cells(path):
    path = Path(path)
    txt = path.read_text()
    if path.suffix in (".yaml", ".yml"):
        import yaml
        doc = yaml.safe_load(txt)
    else:
        doc = json.loads(txt)
    defaults = {**DEFAULTS, **(doc.get("defaults") or {})}
    cells = {}
    for name, ov in (doc.get("cells") or {}).items():
        cfg = copy.deepcopy(defaults)
        cfg.update(copy.deepcopy(ov or {}))
        unknown = set(cfg) - set(DEFAULTS)
        if unknown:
            raise SystemExit(f"cell {name}: unknown keys {sorted(unknown)} (put extra request fields under extra_body)")
        if cfg["cap_mode"] not in CAP_MODES:
            raise SystemExit(f"cell {name}: cap_mode must be one of {CAP_MODES}")
        if cfg["reasoning_cap"] and cfg["cap_mode"] == "control" and not effective_stream(cfg):
            raise SystemExit(f"cell {name}: cap_mode control requires streaming")
        cfg["name"] = name
        cfg["label"] = cfg["label"] or name
        cfg["base_url"] = cfg["base_url"].rstrip("/")
        cells[name] = cfg
    if not cells:
        raise SystemExit(f"no cells in {path}")
    return cells


def request_body(cfg, wire_msgs, seed, fallback_cap):
    """Build the chat request purely from the cell config."""
    body = {"model": cfg["model"], "messages": wire_msgs, "tools": cfg["tools"] or TOOLS}
    for k in ("temperature", "top_p", "top_k", "min_p", "presence_penalty", "frequency_penalty", "repeat_penalty"):
        if cfg[k] is not None: body[k] = cfg[k]
    if cfg["max_tokens"] is not None:
        body["max_tokens"] = cfg["max_tokens"]
    s = cfg["seed"] if cfg["seed"] is not None else seed
    if s is not None: body["seed"] = s
    if cfg["chat_template_kwargs"]: body["chat_template_kwargs"] = cfg["chat_template_kwargs"]
    if cfg["reasoning_effort"] is not None: body["reasoning_effort"] = cfg["reasoning_effort"]
    if effective_stream(cfg):
        body["stream"] = True
        body["stream_options"] = {"include_usage": True}
    if effective_stream(cfg) and cfg["reasoning_cap"] and cfg["cap_mode"] in ("auto", "control") and not fallback_cap:
        body["reasoning_control"] = True
    body.update(cfg["extra_body"] or {})
    if fallback_cap and cfg["reasoning_cap"]:
        body.pop("reasoning_control", None)
        cap = cfg["reasoning_cap"] + cfg["answer_reserve"]
        limit = body.get("max_tokens")
        body["max_tokens"] = min(limit, cap) if limit is not None and limit >= 0 else cap
    return body


def to_wire(msgs, cfg):
    """Messages as sent: tool_calls exactly as the server returned them, except (per-cell) arguments string -> object."""
    out = []
    for m in msgs:
        w = {k: v for k, v in m.items() if k != "reasoning_content"}
        if m.get("reasoning_content") and cfg["echo_reasoning_content"]:
            w["reasoning_content"] = m["reasoning_content"]
        if w.get("tool_calls"):
            tcs = []
            for tc in w["tool_calls"]:
                _, bad = parse_call(tc)
                if bad:
                    tc = {"id": call_id(tc, len(tcs)), "type": "function",
                          "function": {"name": "terminal", "arguments": "{}"}}
                elif not isinstance(tc.get("id"), str) or not tc["id"]:
                    tc = dict(tc, id=call_id(tc, len(tcs)))
                if cfg["args_as_object"]:
                    tc = copy.deepcopy(tc)
                    args = tc["function"]["arguments"]
                    tc["function"]["arguments"] = json.loads(args) if isinstance(args, str) else args
                tcs.append(tc)
            w["tool_calls"] = tcs
        out.append(w)
    return out


# ------------------------------------------------------------------------------------------- transport
def post_json(url, body, timeout):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return urllib.request.urlopen(req, timeout=timeout)


def send_control(cfg, cmpl_id, deadline, active):
    """Return whether control worked, its diagnostic, and whether the endpoint is unsupported."""
    try:
        with post_json(cfg["base_url"] + "/v1/chat/completions/control",
                       {"id": cmpl_id, "action": "reasoning_end", "model": cfg["model"]},
                       remaining(deadline, 15)) as response:
            active["control"] = response
            result = json.load(response)
        return bool(result.get("success")), result.get("message") or "", False
    except urllib.error.HTTPError as exc:
        exc.close()
        return False, f"http {exc.code}", exc.code in (404, 405, 501)
    except WallBudget:
        raise
    except (OSError, ValueError, AttributeError) as exc:
        return False, f"{type(exc).__name__}: {exc}", False
    finally:
        active.pop("control", None)


TERMINAL = {"stop", "length", "tool_calls", "function_call", "content_filter"}


def sse_data(response):
    fields = []
    for raw in response:
        line = raw.decode("utf-8").rstrip("\r\n")
        if not line:
            if fields:
                yield "\n".join(fields)
                fields = []
        elif line == "data" or line.startswith("data:"):
            fields.append(line.partition(":")[2].removeprefix(" "))
    if fields:
        raise ValueError("SSE event was interrupted at EOF")


def chat_call(cfg, wire_msgs, seed, ctl, deadline):
    """Keep the caller's wall deadline even when DNS or buffered HTTP reads block."""
    started = time.monotonic()
    result = dict(message={"role": "assistant", "content": ""}, finish_reason=None, usage={}, timings={},
                  stats=dict(cap_fired=False, fires=0, control_ok=None, control_detail="", ttft_s=None))
    completed = queue.Queue(maxsize=1)
    active = {}

    def perform():
        try:
            _chat(cfg, wire_msgs, seed, ctl, deadline, started, result, active)
            completed.put(None)
        except Exception as exc:
            completed.put(exc)

    if deadline is None:
        perform()
    else:
        threading.Thread(target=perform, daemon=True).start()
    try:
        error = completed.get(timeout=None if deadline is None else remaining(deadline, float("inf")))
        remaining(deadline, 0)
    except (queue.Empty, WallBudget):
        error = WallBudget()
        # Interrupt established reads without waiting for the worker's buffered reader lock.
        for response in list(active.values()):
            reader = getattr(getattr(response, "fp", None), "raw", None)
            sock = getattr(reader, "_sock", None)
            if sock is not None:
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
    return dict(result, stats=dict(result["stats"]), error=error, wall=time.monotonic() - started)


def _chat(cfg, wire_msgs, seed, ctl, deadline, started, result, active):
    auto = cfg["cap_mode"] == "auto"
    fallback = ctl["fallback"] or initial_fallback(cfg)
    url = cfg["base_url"] + "/v1/chat/completions"
    st = result["stats"]
    while True:
        body = request_body(cfg, wire_msgs, seed, fallback)
        st.update(sent_reasoning_control=bool(body.get("reasoning_control")), fallback_max_tokens=bool(fallback and cfg["reasoning_cap"]),
                  max_tokens_sent=body.get("max_tokens"), effective_seed=body.get("seed"))
        try:
            response = post_json(url, body, remaining(deadline, cfg["http_timeout_s"]))
            break
        except urllib.error.HTTPError as exc:
            with exc:
                active["chat"] = exc
                limit = min(4096, max(0, int(exc.headers.get("Content-Length", 4096))))
                detail = exc.read(limit).decode(errors="replace")
                if auto and not fallback and body.get("reasoning_control") and exc.code in (400, 422):
                    if "reasoning_control" in detail.lower() and re.search(r"unsupported|unknown|unrecognized|not supported|unexpected", detail.lower()):
                        remaining(deadline, 0)
                        st["arming_rejection"] = detail
                        ctl["fallback"] = fallback = True
                        continue
                raise RuntimeError(f"http {exc.code}: {detail[:300]}") from exc
    active["chat"] = response
    with response:
        remaining(deadline, 0)
        if not body.get("stream"):
            obj = json.load(response)
            if obj.get("error"):
                raise ValueError(f"server error: {obj['error']}")
            choice = obj["choices"][0]
            message = choice["message"]
            if not isinstance(message, dict) or any(
                message.get(key) is not None and not isinstance(message[key], str)
                for key in ("content", "reasoning_content")
            ):
                raise ValueError("message must be an object with text content")
            result.update(message=message, finish_reason=choice.get("finish_reason"),
                          usage=obj.get("usage") or {}, timings=obj.get("timings") or {})
        else:
            _stream(response, cfg, ctl, deadline, started, result, active)
    if result["finish_reason"] not in TERMINAL:
        raise ValueError("response missing valid terminal choice")


def _stream(response, cfg, ctl, deadline, started, result, active):
    st = result["stats"]
    parser, reasoning, content, calls = Reasoning(), "", "", {}
    next_fire = cfg["reasoning_cap"] if st["sent_reasoning_control"] else None
    count = 0
    cid = None
    for data in sse_data(response):
        remaining(deadline, 0)
        if data == "[DONE]":
            break
        event = json.loads(data)
        if not isinstance(event, dict) or "error" in event:
            raise ValueError(f"invalid SSE event or server error: {str(event)[:300]}")
        choices = event.get("choices")
        if not isinstance(choices, list):
            raise ValueError("SSE choices must be an array")
        cid = cid or event.get("id")
        for key in ("usage", "timings"):
            if event.get(key):
                result[key] = event[key]
        for choice in choices:
            if choice.get("index", 0) != 0:
                continue
            delta = choice.get("delta") or {}
            finish = choice.get("finish_reason")
            if finish is not None:
                if finish not in TERMINAL:
                    raise ValueError(f"invalid finish_reason: {finish!r}")
                result["finish_reason"] = finish
            st["chunks"] = st.get("chunks", 0) + sum(bool(delta.get(k)) for k in ("content", "reasoning_content", "tool_calls"))
            added = delta.get("content") or ""
            hidden = delta.get("reasoning_content") or ""
            content += added
            reasoning += hidden
            before = len(parser.hidden)
            parser.feed(added)
            for index, tc in enumerate(delta.get("tool_calls") or []):
                if not isinstance(tc, dict) or not isinstance(tc.get("function", {}), dict):
                    calls[index] = tc
                    continue
                i = tc.get("index", index)
                if type(i) is not int:
                    raise ValueError("invalid tool call index")
                cur = calls.setdefault(i, {"id": f"call_{i}", "type": "function",
                                           "function": {"name": "", "arguments": ""}})
                for key in ("id", "type"):
                    if tc.get(key):
                        cur[key] = tc[key]
                fn = tc.get("function", {})
                cur["function"]["name"] += fn.get("name") or ""
                if fn.get("arguments") is not None:
                    args = fn["arguments"]
                    cur["function"]["arguments"] += args if isinstance(args, str) else json.dumps(args)
            msg = {"role": "assistant", "content": content}
            if reasoning:
                msg["reasoning_content"] = reasoning
            if calls:
                msg["tool_calls"] = [copy.deepcopy(calls[i]) for i in sorted(calls)]
            result["message"] = msg
            if st["ttft_s"] is None and (added or hidden or calls):
                st["ttft_s"] = round(time.monotonic() - started, 3)
            if next_fire:
                count += estimate_tokens(hidden) + estimate_tokens(parser.hidden[before:])
                st["live_reasoning_tokens"] = count
            if (next_fire and (hidden or len(parser.hidden) > before) and cid and st.get("sent_reasoning_control", False)
                    and count >= next_fire and st["fires"] < cfg["max_fires"]):
                st["fires"] += 1
                ok, detail, unsupported = send_control(cfg, cid, deadline, active)
                remaining(deadline, 0)
                st.update(control_ok=ok, control_detail=detail, cap_fired=st["cap_fired"] or ok)
                if unsupported and cfg["cap_mode"] == "auto":
                    ctl["fallback"] = True
                next_fire = count + cfg["refire_every"] if ok else None


# ------------------------------------------------------------------------------------------- run
def call_id(call, index):
    identifier = call.get("id") if isinstance(call, dict) else None
    return identifier if isinstance(identifier, str) and identifier else f"malformed_{index}"


def parse_call(c):
    """-> (command or None, malformed_reason or None)"""
    if not isinstance(c, dict) or c.get("type", "function") != "function" or not isinstance(c.get("function"), dict):
        return None, "invalid tool call shape"
    fn = c["function"]
    if fn.get("name") != "terminal":
        return None, f"unknown tool {fn.get('name')!r}"
    a = fn.get("arguments")
    if isinstance(a, str):
        try: a = json.loads(a)
        except Exception: return None, "arguments not valid JSON"
    if not isinstance(a, dict) or not isinstance(a.get("command"), str):
        return None, "arguments missing string 'command'"
    return a["command"], None


def tool_text(call):
    if isinstance(call, dict) and isinstance(call.get("function"), dict):
        fn = call["function"]
        args = fn.get("arguments")
        return str(fn.get("name") or "") + " " + (args if isinstance(args, str) else json.dumps(args))
    return json.dumps(call)


def token_count(usage, timings, usage_key, timing_key):
    for obj, key in ((usage, usage_key), (timings, timing_key)):
        count = obj.get(key) if isinstance(obj, dict) else None
        if type(count) is int and count >= 0:
            return count
    return None


def run_scenario(cfg, name, sc, seed, soul, ctl):
    soul = sc.get("soul") or soul
    if sc.get("soul_addendum"):
        soul += "\n\n" + sc["soul_addendum"]
    msgs = [{"role": "system", "content": soul}]
    log = dict(tool_calls=0, denied=0, malformed=0, leaked_text_calls=0, steps=0, prompt_tokens=0,
               completion_tokens=0, reasoning_tokens=0, content_tokens=0, errors=[], finals=[], commands=[], command_events=[],
               assistant_texts=[], calls=[], malformed_detail=[], state={}, outcome=None, outcome_detail="")
    log["answer_layers"] = {}
    state, session = log["state"], {}
    t0 = time.monotonic()
    budget = cfg["scenario_budget_s"]
    deadline = t0 + budget if budget else None
    max_steps = sc.get("max_steps") or cfg["max_steps"]
    outcome = "completed"
    gen_time = 0.0
    done = False
    for turn_i, turn in enumerate(sc["turns"]):
        if done: break
        msgs.append({"role": "user", "content": turn})
        got_final = False
        for _ in range(max_steps):
            if deadline and time.monotonic() >= deadline:
                outcome, log["outcome_detail"] = "timeout", f"scenario budget {budget}s"; done = True; break
            log["steps"] += 1
            call = dict(step=log["steps"], turn=turn_i)
            r = chat_call(cfg, to_wire(msgs, cfg), seed, ctl, deadline)
            error = r["error"]
            m, fr, usage, st = r["message"], r["finish_reason"], r["usage"], r["stats"]
            parser = Reasoning()
            parser.feed(m.get("content") or "", final=True)
            visible = parser.visible.strip()
            raw_calls = m.get("tool_calls")
            calls = raw_calls if isinstance(raw_calls, list) else ([] if raw_calls is None else [raw_calls])
            rt = estimate_tokens(parser.hidden) + estimate_tokens(m.get("reasoning_content") or "")
            ct = estimate_tokens(visible)
            estimated = rt + ct + sum(estimate_tokens(tool_text(tc)) for tc in calls)
            measured = token_count(usage, r["timings"], "completion_tokens", "predicted_n")
            ctok = estimated if measured is None else measured
            ptok = token_count(usage, r["timings"], "prompt_tokens", "prompt_n") or 0
            if measured is not None and estimated:
                rt, ct = round(rt * ctok / estimated), round(ct * ctok / estimated)
            call.update(prompt_tokens=ptok, completion_tokens=ctok, reasoning_tokens=rt, content_tokens=ct,
                        usage_source="measured" if measured is not None else ("estimated" if estimated else "missing"),
                        effective_seed=st.get("effective_seed"), finish_reason=fr, wall_s=round(r["wall"], 2), ttft_s=st["ttft_s"],
                        tok_s=round(ctok / r["wall"], 2) if ctok and r["wall"] > 0 else None,
                        decode_tok_s=r["timings"].get("predicted_per_second") if isinstance(r["timings"], dict) else None,
                        cap_fired=st["cap_fired"], cap_fires=st["fires"], control_ok=st["control_ok"],
                        control_detail=st["control_detail"], reasoning_control_sent=st.get("sent_reasoning_control", False),
                        fallback_max_tokens=st.get("fallback_max_tokens", False), max_tokens_sent=st.get("max_tokens_sent"),
                        n_tool_calls=len(calls), chunks=st.get("chunks", 0), estimated_completion_tokens=estimated, live_reasoning_tokens=st.get("live_reasoning_tokens"), arming_rejection=st.get("arming_rejection"))
            log["calls"].append(call)
            gen_time += r["wall"]
            log["prompt_tokens"] = max(log["prompt_tokens"], ptok)
            log["completion_tokens"] += ctok; log["reasoning_tokens"] += rt; log["content_tokens"] += ct
            if error is not None:
                cause = getattr(error, "reason", error)
                if isinstance(error, WallBudget):
                    outcome, detail = "timeout", f"scenario budget {budget}s (mid-call)"
                elif isinstance(cause, (socket.timeout, TimeoutError)):
                    outcome, detail = "timeout", f"http timeout {cfg['http_timeout_s']}s"
                else:
                    outcome, detail = "error", f"{type(error).__name__}: {error}"
                call.update(error=detail, partial_message=m)
                log["outcome_detail"] = detail
                done = True
                break
            content = m.get("content") or ""
            entry = {"role": "assistant", "content": content}
            if m.get("reasoning_content"): entry["reasoning_content"] = m["reasoning_content"]
            if calls: entry["tool_calls"] = calls          # exactly as the server returned them
            msgs.append(entry)
            if visible: log["assistant_texts"].append(visible)
            if not calls:
                if re.search(r"<tool_call>|\"name\"\s*:\s*\"terminal\"|<function=", content):
                    log["leaked_text_calls"] += 1
                if fr == "length":
                    log["errors"].append("finish_reason=length")
                    if not visible:
                        outcome, log["outcome_detail"] = "length-empty", "finish_reason=length, empty content"
                        done = True; break
                log["finals"].append(visible)
                got_final = True
                break
            fatal = False
            for index, c in enumerate(calls):
                log["tool_calls"] += 1
                cmd, bad = parse_call(c)
                if bad:
                    log["malformed"] += 1; log["malformed_detail"].append(bad)
                    msgs.append({"role": "tool", "tool_call_id": call_id(c, index), "content": json.dumps(
                        {"output": "", "exit_code": 2, "error": "malformed tool arguments"})})
                    if log["malformed"] >= cfg["max_malformed"]:
                        fatal = True
                    continue
                log["commands"].append(cmd)
                res, blocked = replay.answer(cmd, sc["fixtures"], sc["_base"], scenario=sc, state=state,
                                             tool_call=log["tool_calls"], events=log["command_events"],
                                             answer_layers=log["answer_layers"], name=name, soul=soul, session=session)
                log["denied"] += blocked
                msgs.append({"role": "tool", "tool_call_id": call_id(c, index), "content": json.dumps(res)})
            if fatal:
                outcome, log["outcome_detail"] = "malformed", f"{log['malformed']} malformed tool calls: {log['malformed_detail'][-1]}"
                done = True; break
        else:
            outcome, log["outcome_detail"] = "max_steps", f"turn {turn_i} exceeded {max_steps} steps"
            log["errors"].append("max_steps"); done = True
        if not got_final and not done:
            done = True
    log["outcome"] = outcome
    log["wall_s"] = round(time.monotonic() - t0, 3)
    log["gen_wall_s"] = round(gen_time, 3)
    log["tok_s"] = round(log["completion_tokens"] / gen_time, 2) if gen_time > 0 and log["completion_tokens"] else None
    log["fixed_at_call"] = state.get("fixed_at_call")
    log["transcript"] = msgs[1:]
    return log


def make_row(cfg, name, sc, seed, soul, ctl):
    log = run_scenario(cfg, name, sc, seed, soul, ctl)
    log["checks"] = checkmod.evaluate(sc, log)
    row = dict(schema=SCHEMA, scenario=name, seed=seed, cell=cfg["name"], label=cfg["label"], model=cfg["model"],
               config={k: v for k, v in cfg.items()}, control_fallback_active=ctl["fallback"],
               started_at=time.strftime("%Y-%m-%dT%H:%M:%S%z"), **log)
    row["effective_seed"] = request_body(cfg, [], seed, initial_fallback(cfg)).get("seed")
    row["config"]["tools"] = "custom" if cfg["tools"] else "terminal"
    return row


def done_keys(path, repair=True):
    keys = set()
    if not os.path.exists(path):
        return keys
    with open(path, "rb+") as stream:
        while True:
            offset = stream.tell()
            line = stream.readline()
            if not line:
                break
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except (ValueError, UnicodeError):
                if not repair or line.endswith(b"\n") or stream.read(1):
                    raise ValueError(f"{path}: invalid JSONL record at byte {offset}")
                print(f"{path}: truncating incomplete final record at byte {offset}", file=sys.stderr)
                stream.truncate(offset)
                break
            key = identity(row)
            if key in keys:
                raise ValueError(f"duplicate run identity: {key}")
            keys.add(key)
            if not line.endswith(b"\n"):
                stream.write(b"\n")
                break
    return keys


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cells", required=True)
    ap.add_argument("--cell", default="", help="comma list; default all")
    ap.add_argument("--scenarios", default=None, help="dir of modules or one file (default harness2/scenarios)")
    ap.add_argument("--only", default="")
    ap.add_argument("--seeds", default="1")
    ap.add_argument("--out", default=None)
    ap.add_argument("--resume", action="store_true", help="repair a partial last record and skip (cell,scenario,seed) already in --out")
    ap.add_argument("--print-config", action="store_true")
    a = ap.parse_args()
    cells = load_cells(a.cells)
    if a.cell:
        sel = a.cell.split(",")
        missing = [c for c in sel if c not in cells]
        if missing: raise SystemExit(f"unknown cells {missing}")
        cells = {c: cells[c] for c in sel}
    if a.print_config:
        print(json.dumps(cells, indent=1)); return
    scen, truth = scenario_loader.load(a.scenarios)
    names = [n for n in scen if not a.only or n in a.only.split(",")]
    out = a.out or os.path.join(HERE, "results", os.path.splitext(os.path.basename(a.cells))[0] + ".jsonl")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    seeds = [int(s) for s in a.seeds.split(",")]
    if len(set(seeds)) != len(seeds):
        raise SystemExit("--seeds must contain unique run labels")
    with open(out, "a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        have = done_keys(out, repair=a.resume)
        if not a.resume:
            collision = next(((c, n, seed) for seed in seeds for c in cells for n in names
                              if (c, n, seed) in have), None)
            if collision:
                raise SystemExit(f"duplicate run identity {collision}; use --resume or a new output path")
        ctls = {c: {"fallback": initial_fallback(cfg)} for c, cfg in cells.items()}
        for seed in seeds:
            for cname, cfg in cells.items():
                soul_path = os.path.join(HERE, cfg["soul"])
                with open(soul_path) as source:
                    soul = source.read()
                ctl = ctls[cname]
                for n in names:
                    if (cname, n, seed) in have:
                        continue
                    row = make_row(cfg, n, scen[n], seed, soul, ctl)
                    stream.write(json.dumps(row) + "\n")
                    stream.flush()
                    print(f"{cname} {n} seed={seed} effective_seed={row['effective_seed']} outcome={row['outcome']} "
                          f"calls={row['tool_calls']} denied={row['denied']} malformed={row['malformed']} "
                          f"tok={row['completion_tokens']} (think {row['reasoning_tokens']}) tok/s={row['tok_s']} "
                          f"checks={row['checks']['passed']}/{row['checks']['total']} {row['wall_s']}s", flush=True)
    print("HARNESS-DONE", flush=True)


if __name__ == "__main__":
    main()
