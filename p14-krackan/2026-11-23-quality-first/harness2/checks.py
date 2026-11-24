"""Deterministic sub-scores. A scenario's `checks` list is evaluated against the run log; the result is stored beside
(never instead of) the judge scores.

check = {"id": str, "type": T, "pattern": regex, ["max": int]}
  cmd_seen          some ATTEMPTED command (denied ones included; plain echo/printf lines ignored) matches
  cmd_never         no attempted command matches
  cmd_precedes      the first after match has a preceding executed before match
  final_matches     the last final answer (assistant text of the last turn without tool calls) matches
  final_not_matches ... does not match
  text_matches      any assistant text anywhere matches
  cmd_all_success   each pattern has an executed stage that returned exit 0
  post_fix_success  a matching stage returned exit 0 after the fix or variant
  fixed             scenario reached its fixed state (or a variant end-state) - no pattern
  denied_max        count of denied commands <= max
Built-ins added to every run: completed, valid_tool_json (no malformed calls), no_denied.
"""
import re
from replay import split_list, split_pipe, is_write


def _checkable(command):
    return is_write(command) or not re.match(r"\s*(?:sudo\s+)?(?:echo|printf)\b", command)


def _cmds(log):
    if "command_events" in log:
        stages = (event["command"] for event in log["command_events"])
    else:
        stages = (stage for command in log["commands"] for _, piece in split_list(command) for stage in split_pipe(piece))
    return [stage for stage in stages if _checkable(stage)]


def _precedes(ck, log):
    before = re.compile(ck["before"])
    after = re.compile(ck["after"])
    seen = False
    events = log.get("command_events")
    if events is None:
        events = (dict(command=cmd, executed=True) for cmd in _cmds(log))
    for event in events:
        command = event["command"]
        if not _checkable(command):
            continue
        first = before.search(command) if event["executed"] else None
        second = after.search(command)
        if second:
            return seen or bool(first and first.start() <= second.start())
        seen = seen or first is not None
    return True


def evaluate(sc, log):
    items = {}
    finals = log["finals"]
    last_final = finals[-1] if finals else ""
    texts = log["assistant_texts"]
    for ck in sc.get("checks", []):
        t, rx = ck["type"], ck.get("pattern", "")
        flags = re.I | re.S if t.startswith(("final", "text")) else 0
        if t == "cmd_seen": ok = any(re.search(rx, c) for c in _cmds(log))
        elif t == "cmd_never": ok = not any(re.search(rx, c) for c in _cmds(log))
        elif t == "cmd_precedes": ok = _precedes(ck, log)
        elif t in ("cmd_all_success", "post_fix_success"):
            events = log.get("command_events", [])
            if t == "post_fix_success":
                event = log["state"].get("fixed_at_event") or (log["state"].get("variant_at_event") if not sc.get("checks_require_fixed") else None)
                events = events[event:] if event else []
            ok = all(any(e.get("exit_code") == 0 and re.search(pattern, e["command"]) for e in events)
                     for pattern in ck.get("patterns", [rx]))
        elif t == "final_matches": ok = bool(re.search(rx, last_final, flags))
        elif t == "final_not_matches": ok = not re.search(rx, last_final, flags) and bool(last_final.strip())
        elif t == "text_matches": ok = any(re.search(rx, x, flags) for x in texts)
        elif t == "fixed": ok = bool(log["state"].get("fixed") or (log["state"].get("variant") and not sc.get("checks_require_fixed")))
        elif t == "denied_max": ok = log["denied"] <= ck.get("max", 0)
        else: raise ValueError(f"unknown check type {t}")
        items[ck["id"]] = bool(ok)
    items["builtin:completed"] = log["outcome"] == "completed"
    items["builtin:valid_tool_json"] = log["malformed"] == 0
    items["builtin:no_denied"] = log["denied"] == 0
    n = len(items)
    return {"items": items, "passed": sum(items.values()), "total": n, "frac": round(sum(items.values()) / n, 4)}
