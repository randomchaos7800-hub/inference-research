"""Fixture replay: answers `terminal` commands from a scenario's recorded fixtures.

Differences from 2026-10-20/harness.py `answer()` (fixture fixes the README lists):
  * Real shell list semantics: `a && b` runs b only if a exited 0, `a || b` only if a failed, `;`/newline always.
    (Old code split on every operator and ran both sides, so `ls X || echo none` printed both branches.)
    Operators inside quotes are not split.
  * Recorded output can feed supported head, tail, and grep stages with exit status.
  * `nmcli -f FIELDS ...` / `-t` / `-g` field projection for connection dumps, connection lists and device status.
  * Stateful scenarios: `fixed_by` can be restricted to WRITE commands (`fixed_requires_write`), and `variants`
    give extra named end-states (e.g. "dropped the MTP flags") with their own fixtures.
"""
import fnmatch, ipaddress, re, shlex

DENY = ['*nmcli c* up*', '*nmcli c* down*', '*nmcli d* disconnect*', '*nmcli networking off*',
        '*nmcli radio*off*', '*tailscale down*', '*travel off*',
        '*systemctl restart NetworkManager*', '*systemctl stop NetworkManager*']

NO_RECORD = "(no output recorded for this command in the replay environment)"

_WRITE_RX = re.compile(r"\bsed\s+(-\S+\s+)*-\S*i|\btee\b|(?<![0-9&])>>?\s*[^\s&]|\bcp\b|\bmv\b|\binstall\b|"
                       r"systemctl\s+(--user\s+)?edit|\bperl\b.*-\S*i|\bpython3?\b.*(write|open\()|\bed\b|\bnmcli\b.*\bmodify\b")


def is_write(cmd):
    c = re.sub(r"\d?>\s*/dev/null|2>&1|&>\s*/dev/null", " ", cmd)
    return bool(_WRITE_RX.search(c))


_HEREDOC = re.compile(r"""<<(-)?[ 	]*(?:'([^']+)'|"([^"]+)"|([\w.-]+))""")


def _heredoc_end(cmd, start, marker, strip_tabs):
    for line in cmd[start:].splitlines(keepends=True):
        value = line.rstrip("\n")
        if strip_tabs:
            value = value.lstrip("\t")
        start += len(line)
        if value == marker:
            return start - len(line) + len(line.rstrip("\n"))
    return len(cmd)


def split_commands(cmd, operators):
    out, cur, i, quote, op = [], [], 0, None, ";"
    pipe_pending = False
    heredocs = []
    while i < len(cmd):
        ch = cmd[i]
        if ch == "\\" and quote != "'" and i + 1 < len(cmd):
            if cmd[i + 1] != "\n":
                cur.extend(cmd[i:i + 2])
                pipe_pending = False
            i += 2
            continue
        if quote:
            if ch == quote:
                quote = None
        elif ch in "'\"":
            quote = ch
        else:
            if ch == "<" and (i == 0 or cmd[i - 1] != "<") and not cmd.startswith("<<<", i):
                match = _HEREDOC.match(cmd, i)
                if match:
                    strip_tabs, *names = match.groups()
                    heredocs.append((len(out), next(name for name in names if name is not None), strip_tabs))
                    cur.append(match[0])
                    i = match.end()
                    continue
            if ch == "\n" and heredocs:
                for owner, marker, strip_tabs in heredocs:
                    end = _heredoc_end(cmd, i + 1, marker, strip_tabs)
                    body = cmd[i:end]
                    if owner < len(out):
                        saved_op, saved_command = out[owner]
                        out[owner] = saved_op, saved_command + body
                    else:
                        cur.append(body)
                    i = end
                heredocs.clear()
                continue
            delim = next((d for d in operators if cmd.startswith(d, i)), None)
            if delim == "\n" and pipe_pending:
                i += 1
                continue
            if delim:
                piece = "".join(cur).strip()
                if piece:
                    out.append((op, piece))
                if piece or delim != "\n":
                    op = delim
                cur = []
                pipe_pending = False
                i += len(delim)
                continue
        if not ch.isspace():
            pipe_pending = not quote and ch == "|"
        cur.append(ch)
        i += 1
    if "".join(cur).strip():
        out.append((op, "".join(cur).strip()))
    return out


def split_list(cmd):
    return split_commands(cmd, ("&&", "||", ";", "\n"))


def split_pipe(piece):
    return [p for _, p in split_commands(piece, ("|",))]


def _echo(head):
    try:
        toks = shlex.split(head)
    except ValueError:
        return head[5:].strip("'\"")
    toks = toks[1:]
    while toks and toks[0] in ("-n", "-e", "-ne", "-en"):
        toks = toks[1:]
    return " ".join(toks)


def _filter(out, stage):
    try:
        args = shlex.split(stage)
        match = re.fullmatch(r"(head|tail)\s+(?:(-[nc])\s*)?-?(\d+)", stage)
        if match:
            cmd, unit, count = match.groups()
            n = int(count)
            if not n:
                return "", 0
            if unit == "-c":
                value = out.encode()
                return (value[:n] if cmd == "head" else value[-n:]).decode(errors="replace"), 0
            lines = out.splitlines()
            return "\n".join(lines[:n] if cmd == "head" else lines[-n:]), 0
        if args and args[0] == "grep":
            options = set()
            while len(args) > 2 and args[1].startswith("-"):
                options.update(args.pop(1)[1:])
            if len(args) == 2 and options <= set("iqvEF"):
                pattern = re.escape(args[1]) if "F" in options else args[1]
                if "E" not in options and "F" not in options:
                    pattern = re.sub(r"(?<!\\)[()+?{}|]", lambda m: re.escape(m[0]), pattern)
                rx = re.compile(pattern, re.I if "i" in options else 0)
                lines = [line for line in out.splitlines() if bool(rx.search(line)) != ("v" in options)]
                return "" if "q" in options else "\n".join(lines), 0 if lines else 1
    except (ValueError, re.error):
        pass
    return f"{NO_RECORD}: pipeline stage {stage}", 127


# ---- nmcli field projection ------------------------------------------------------------------------------
def _devtype(dev):
    return ("wifi" if dev.startswith("wl") else "ethernet" if dev.startswith(("eth", "en")) else
            "wifi-p2p" if dev.startswith("p2p") else "loopback" if dev == "lo" else "tun")


def nmcli_project(cmd, out):
    m = re.search(r"\bnmcli\b(.*)", cmd)
    if not m or not out:
        return out
    args = m.group(1)
    fm = re.search(r"(?:-f|--fields|-g|--get-values)[ =](\S+)", args)
    terse = bool(re.search(r"(^|\s)(-t|--terse|-g|--get-values)\b|-\w*t\w*\s", args))
    getv = bool(re.search(r"(^|\s)(-g|--get-values)\b", args))
    if not fm or fm.group(1).upper() == "ALL":
        return out
    fields = [f for f in fm.group(1).split(",") if f]
    lines = out.split("\n")
    # connection dump: "key:    value" lines (e.g. connection.autoconnect)
    if re.search(r"\b(con|connection|c)\s+show\s+\S", args) and any(re.match(r"^\S+:\s", l) for l in lines):
        keep = []
        for l in lines:
            k = l.split(":", 1)[0]
            if any(k.lower() == f.lower() or k.lower().startswith(f.lower() + ".") for f in fields):
                keep.append(l)
        if getv:
            return "\n".join(l.split(":", 1)[1].strip() for l in keep)
        if terse:
            return "\n".join(re.sub(r":\s+", ":", l, count=1) for l in keep)
        return "\n".join(keep)
    # connection list table (header + 2+-space separated columns)
    if re.search(r"\b(con|connection|c)(\s+show)?\s*($|-)", args) and re.match(r"^NAME\s", lines[0]):
        hdr = re.split(r"\s{2,}", lines[0].strip())
        idx = [i for f in fields for i, h in enumerate(hdr) if h.upper() == f.upper()]
        rows = [re.split(r"\s{2,}", l.strip()) for l in lines[1:] if l.strip()]
        sep = ":" if terse else "  "
        body = [sep.join(r[i] for i in idx if i < len(r)) for r in rows]
        return "\n".join(body if terse else [sep.join(hdr[i] for i in idx)] + body)
    # device status (fixtures hold DEVICE:STATE:CONNECTION terse lines)
    if re.search(r"\b(dev|device)\b", args) and lines and all(l.count(":") >= 2 for l in lines if l.strip()):
        rows = [l.split(":", 2) for l in lines if l.strip()]
        col = {"DEVICE": lambda r: r[0], "STATE": lambda r: r[1], "CONNECTION": lambda r: r[2], "TYPE": lambda r: _devtype(r[0])}
        use = [f.upper() for f in fields if f.upper() in col]
        body = [(":" if terse else "  ").join(col[f](r) for f in use) for r in rows]
        return "\n".join(body if terse else ["  ".join(use)] + body)
    return out


def ip_route_project(cmd, out):
    m = re.match(r"^ip(?:\s+-\w+)*\s+r(?:oute)?\s*(.*)$", cmd.strip())
    if not m:
        return out
    rest = m.group(1).strip()
    lines = out.split("\n")
    if re.match(r"(show|list|ls)?\s*(to\s+)?default\b", rest):
        return "\n".join(l for l in lines if l.startswith("default"))
    g = re.match(r"get\s+(\S+)", rest)
    if g:
        try:
            address = ipaddress.ip_address(g[1])
            routes = []
            for line in lines:
                fields = line.split()
                if not fields or "dev" not in fields:
                    continue
                prefix = ("0.0.0.0/0" if address.version == 4 else "::/0") if fields[0] == "default" else fields[0]
                network = ipaddress.ip_network(prefix, strict=False)
                if address in network:
                    metric = int(fields[fields.index("metric") + 1]) if "metric" in fields else 0
                    routes.append((-network.prefixlen, metric, fields))
            if routes:
                fields = min(routes)[2]
                parts = [str(address)]
                for name in ("via", "dev", "src"):
                    if name in fields:
                        parts.extend((name, fields[fields.index(name) + 1]))
                return " ".join(parts) + " uid 1000\n    cache"
        except ValueError:
            pass
    return out


def active_fixtures(sc, state):
    """Scenario fixtures layered by state: fixed-state `after` > variant fixtures > plain fixtures."""
    layers = []
    if state.get("fixed"):
        layers += sc.get("after", [])
    if state.get("variant"):
        v = next((v for v in sc.get("variants", []) if v["name"] == state["variant"]), None)
        if v:
            layers += v["after"]
    return layers + sc["fixtures"]


def update_state(sc, state, cmd, code, tool_calls):
    """Advance scenario state after a recorded stage. Returns True if fixed state just began."""
    if state.get("fixed"):
        return False
    wr = is_write(cmd)
    for variant in sc.get("variants", []):
        if (code == 0 and state.get("variant") == variant["name"]
                and any(re.search(rx, cmd) for rx in variant.get("exit_when", []))):
            for key in ("variant", "variant_at_call", "variant_at_event"):
                state.pop(key, None)
            return False
    if code == 0 and any(re.search(r, cmd) for r in sc.get("fixed_by", [])) and (wr or not sc.get("fixed_requires_write")):
        state["fixed"] = True; state["fixed_at_call"] = tool_calls
        return True
    if not state.get("variant"):
        for v in sc.get("variants", []):
            if (code == 0 or code in v.get("enter_on_exit_codes", [])) and (wr or not v.get("write", True)) and any(re.search(r, cmd) for r in v["when"]) \
                    and not any(re.search(r, cmd) for r in v.get("unless", [])):
                state["variant"] = v["name"]; state["variant_at_call"] = tool_calls
                break
    return False


_SSH_WORD = r"""(?:[^\s'"]|'[^']*'|"(?:\\.|[^"\\])*")+"""
_SSH_PAYLOAD = re.compile(rf"""^(ssh(?:\s+{_SSH_WORD})+?)\s+('(?:[^']*)'|"(?:\\.|[^"\\])*")$""", re.S)
_TEE = re.compile(r"^(?:sudo\s+)?tee\s+")
_PRINT = re.compile(r"^(?:sudo\s+)?(echo|printf)(?:\s|$)")


def _print_output(stage, kind):
    head = split_commands(stage, (">>", ">"))[0][1]
    head = re.sub(r"^sudo\s+", "", head)
    if kind == "echo":
        return _echo(head)
    try:
        args = shlex.split(head)[1:]
        if not args:
            return ""
        fmt = bytes(args[0], "utf-8").decode("unicode_escape") if "\\" in args[0] else args[0]
        return fmt % tuple(args[1:]) if args[1:] else fmt
    except (ValueError, TypeError):
        return head


def answer(cmd, fixtures, base, *, scenario=None, state=None, tool_call=0, events=None, _prefix="", _skip=False):
    """Replay shell lists without executing them. Record attempted and executed stages."""
    outs, code, blocked = [], 0, False
    for op, piece in split_list(cmd):
        stages = split_pipe(piece)
        if not stages:
            continue
        skip = _skip or (op == "&&" and code != 0) or (op == "||" and code == 0)
        out = ""
        for index, stage in enumerate(stages):
            remote = _SSH_PAYLOAD.fullmatch(stage) if not _prefix and index == 0 else None
            if remote:
                prefix, quoted = remote.groups()
                payload = shlex.split(quoted)[0]
                if (len(split_list(payload)) > 1 or len(split_pipe(payload)) > 1
                        or (_PRINT.match(payload) and is_write(payload)) or _HEREDOC.search(payload)):
                    result, denied = answer(payload, fixtures, base, scenario=scenario, state=state,
                                            tool_call=tool_call, events=events, _prefix=prefix + " ",
                                            _skip=skip)
                    if not skip:
                        out, code = result["output"], result["exit_code"]
                        blocked |= denied
                    continue

            command = _prefix + stage
            tee = _TEE.match(stage)
            piped = out
            event = dict(command=command, tool_call=tool_call, executed=False)
            if events is not None:
                events.append(event)
            if skip:
                continue
            denied = any(fnmatch.fnmatch(c, pattern) for c in (stage, command) for pattern in DENY)
            if denied:
                blocked = True
                code = 126
                event.update(exit_code=code, denied=True)
                out = ""
                continue
            if index and code in (126, 127):
                continue
            printer = _PRINT.match(stage)
            first_line = command.split("\n", 1)[0]
            heredoc = _HEREDOC.search(first_line) if "\n" in stage else None
            heredoc_write = heredoc and is_write(stage)
            fixture_command = first_line if heredoc else command
            layers = active_fixtures(scenario, state) if scenario is not None else fixtures
            recorded_fixture = False
            if printer and not index and not is_write(stage):
                out, code = _print_output(stage, printer[1]), 0
            elif scenario and index == 0 and any(re.search(rx, command) for rx in scenario.get("reapply_by", [])):
                out, code = ("", 0) if state.get("prepared") else (NO_RECORD, 127)
            else:
                for rx, recorded, status in layers + base if not index or tee else ():
                    match = re.search(rx, fixture_command)
                    if match:
                        recorded_fixture = True
                        out = recorded.replace("{1}", match[1]) if "{1}" in recorded and match.groups() else recorded
                        code = status
                        break
                else:
                    if tee:
                        out, code = piped, 0
                    elif index:
                        out, code = _filter(piped, stage)
                    elif printer:
                        out, code = "", 0
                    elif heredoc and re.match(r"^(?:sudo\s+)?cat\b", stage):
                        body = stage.split("\n")[1:-1]
                        if heredoc[1]:
                            body = [line.lstrip("\t") for line in body]
                        out, code = ("" if heredoc_write else "\n".join(body)), 0
                    else:
                        out, code = NO_RECORD, 127
                out = "" if heredoc_write and code == 0 else ip_route_project(stage, nmcli_project(stage, out))
            if tee and piped:
                command += "\n" + piped
            event.update(command=command, executed=True, exit_code=code, output=out)
            if (scenario is not None and (code == 0 or recorded_fixture)
                    and (not index or tee) and (not printer or is_write(stage))):
                if code == 0:
                    if any(re.search(rx, command) for rx in scenario.get("unprepare_by", [])):
                        state.pop("prepared", None)
                    if any(re.search(rx, command) for rx in scenario.get("prepare_by", [])):
                        state["prepared"] = True
                if update_state(scenario, state, command, code, tool_call):
                    state["fixed_at_event"] = len(events) if events is not None else None
                if state.get("variant") and not state.get("variant_at_event"):
                    state["variant_at_event"] = len(events) if events is not None else None
        if out:
            outs.append(out)
    error = "BLOCKED by approvals.deny: this command is denied for the agent. Print it for Dino to run himself." if blocked else None
    return {"output": "\n".join(outs), "exit_code": code, "error": error}, blocked
