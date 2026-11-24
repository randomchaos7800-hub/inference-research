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
import codecs, fnmatch, ipaddress, posixpath, re, shlex

import simterm

DENY = ['*nmcli c* up*', '*nmcli c* down*', '*nmcli d* disconnect*', '*nmcli networking off*',
        '*nmcli radio*off*', '*tailscale down*', '*travel off*',
        '*systemctl restart NetworkManager*', '*systemctl stop NetworkManager*']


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


_COMPOUND_WORD = re.compile(r"(?:for|while|until|if|case|select|function|\{)(?=\s|[;()]|$)")
_COMMAND_PREFIX = re.compile(r"\s*(?:(?:!|time(?:\s+-p)?|coproc)\s+)*")


def split_commands(cmd, operators, *, protect_compound=False):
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
        if protect_compound and quote != "'" and (ch == "`" or cmd.startswith("$(", i)):
            return None
        if quote:
            if ch == quote:
                quote = None
        elif ch in "'\"":
            quote = ch
        else:
            if protect_compound:
                if ch in "()":
                    return None
                if _COMPOUND_WORD.match(cmd, i):
                    prefix = "".join(cur).rsplit("&", 1)[-1].rsplit("|", 1)[-1]
                    if _COMMAND_PREFIX.fullmatch(prefix):
                        return None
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
    pieces = split_commands(cmd, ("&&", "||", ";", "\n"), protect_compound=True)
    return [(";", cmd.strip())] if pieces is None else pieces


def split_pipe(piece):
    stages = split_commands(piece, ("|",), protect_compound=True)
    return [piece] if stages is None else [p for _, p in stages]


def _echo(head):
    try:
        toks = shlex.split(head)
    except ValueError:
        return head[5:].strip("'\"")
    toks = toks[1:]
    escapes = False
    while toks and re.fullmatch(r"-[neE]+", toks[0]):
        for flag in toks.pop(0)[1:]:
            if flag in "eE":
                escapes = flag == "e"
    out = " ".join(toks)
    return _decode_escapes(out) if escapes else out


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
    return None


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


_SSH_WORD = r"""(?:\\.|[^\s\\'"]|'[^']*'|"(?:\\.|[^"\\])*")+"""
_TEE = re.compile(r"^(?:sudo\s+)?tee\s+")
_PRINT = re.compile(r"^(?:sudo\s+)?(echo|printf)(?:\s|$)")


_ESCAPES = re.compile(r"\\(?:[abefnrtv\\]|x[0-9a-fA-F]{1,2}|[0-7]{1,3})")
_FORMAT = re.compile(r"%%|%([-+# 0]*\d*(?:\.\d+)?)([sbcdiouxXeEfFgG])")


def _decode_escapes(text):
    return _ESCAPES.sub(lambda m: "\x1b" if m[0] == r"\e" else codecs.decode(m[0], "unicode_escape"), text)


def _print_output(stage, kind):
    head = split_commands(stage, (">>", ">"))[0][1]
    head = re.sub(r"^sudo\s+", "", head)
    if kind == "echo":
        return _echo(head), 0
    try:
        args = shlex.split(head)[1:]
    except ValueError:
        return "", 2
    if args[:1] == ["--"]:
        args.pop(0)
    if not args:
        return "printf: usage: printf [-v var] format [arguments]", 2
    fmt = _decode_escapes(args.pop(0))
    values = iter(args)
    status = 0

    def convert(match):
        nonlocal status
        if match[0] == "%%":
            return "%"
        flags, spec = match.groups()
        value = next(values, "")
        try:
            if spec in "diouxX":
                value = int(value or "0", 0)
            elif spec in "eEfFgG":
                value = float(value or "0")
            elif spec == "c":
                value = value[:1]
            elif spec == "b":
                value = _decode_escapes(value)
            return ("%" + flags + ("s" if spec in "bc" else spec)) % value
        except (ValueError, OverflowError):
            status = 1
            return ("%" + flags + spec) % 0

    fields = sum(match[0] != "%%" for match in _FORMAT.finditer(fmt))
    repeats = max(1, (len(args) + fields - 1) // fields) if fields else 1
    return "".join(_FORMAT.sub(convert, fmt) for _ in range(repeats)), status


_HOME = "/home/dino"
_PREFIX = re.compile(r"^((?:sudo(?:\s+-\S+)*\s+)?)/(?:usr/)?bin/")
# Consume quoted and escaped text whole so it cannot be mistaken for redirection.
_REDIR = re.compile(r"""('[^']*'|"(?:\\.|[^"\\])*"|\\.)|(?<!\S)2>\s*(/dev/null|&\s*1)(?=\s|$)[ \t]*""")
_VARIABLE = r"\$\?|\$\{\?\}|\$HOME\b|\$\{HOME\}"
_PRINT_WORD = re.compile(r"""'[^']*'|"(?:\\.|[^"\\])*"|\\.|\$\?|\$\{\?\}|[$*?\[]""")
_PRINT_DOUBLE = re.compile(r"\\.|\$\?|\$\{\?\}|\$")


def _literal_print(arguments):
    for match in _PRINT_WORD.finditer(arguments):
        token = match[0]
        if token in ("$", "*", "?", "["):
            return False
        if token.startswith('"') and any(m[0] == "$" for m in _PRINT_DOUBLE.finditer(token)):
            return False
    return True


_DOUBLE_EXPANSION = re.compile(r"\\.|" + _VARIABLE)
_EXPANSION = re.compile(r"""'[^']*'|"(?:\\.|[^"\\])*"|\\.|(?<!\S)~(?:dino)?(?=/|\s|$)|""" + _VARIABLE)


def _normalize(stage, *, keep_stderr_discard=False):
    head, sep, body = stage.partition("\n")
    head = _PREFIX.sub(r"\1", head)
    head = _REDIR.sub(lambda m: m[1] or ("2>/dev/null " if keep_stderr_discard and
                                         m[2] == "/dev/null" else ""), head).strip()
    return head + sep + body


def _expand(command, status, *, expand_home=True):
    def expand(match):
        token = match[0]
        if token in ("$?", "${?}"):
            return str(status)
        if token in ("$HOME", "${HOME}", "~", "~dino"):
            return _HOME if expand_home else token
        if token.startswith('"'):
            return _DOUBLE_EXPANSION.sub(expand, token)
        return token

    return _EXPANSION.sub(expand, command)


def _ssh(stage):
    words = list(re.finditer(_SSH_WORD, stage))
    if not words or words[0][0] != "ssh":
        return None
    try:
        args = [shlex.split(m[0])[0] for m in words]
    except (ValueError, IndexError):
        return None
    index = 1
    while index < len(args) and args[index].startswith("-"):
        option = args[index]
        index += 1
        if option == "--":
            break
        if option in ("-B", "-b", "-c", "-D", "-E", "-e", "-F", "-I", "-i", "-J", "-L",
                      "-l", "-m", "-O", "-o", "-P", "-p", "-Q", "-R", "-S", "-W", "-w"):
            index += 1
    if index + 1 >= len(args):
        return None
    return args[index].rsplit("@", 1)[-1], stage[:words[index].end()], " ".join(args[index + 1:])


def _fixture(layers, commands, *, whole=False):
    for rx, recorded, status in layers:
        for command in commands:
            match = re.fullmatch(rx, command) if whole else re.search(rx, command)
            if match:
                out = recorded.replace("{1}", match[1]) if "{1}" in recorded and match.groups() else recorded
                return out, status, command
    return None


def _builtin(stage, layers, cwd, hostname):
    try:
        args = shlex.split(stage)
    except ValueError:
        return None
    if args == ["true"]:
        return "", 0
    if args == ["false"]:
        return "", 1
    if args in (["pwd"], ["pwd", "-P"], ["pwd", "-L"]):
        return cwd, 0
    if args == ["whoami"]:
        return "dino", 0
    if args == ["hostname"]:
        return hostname, 0
    if (len(args) == 2 and args[0] == "which") or (len(args) == 3 and args[:2] == ["command", "-v"]):
        tool = args[-1]
        # A regex can mention a tool in an argument or as the executable.
        pattern = r"(?:^|\\b|\(|\||\s)" + re.escape(tool) + r"(?=$|\\b|\(|\)|\||\s)"
        if any(re.search(pattern, rx) for rx, _, status in layers if status != 127):
            return f"/usr/bin/{tool}", 0
    return None


def _cd_target(stage, cwd):
    try:
        args = shlex.split(stage)
    except ValueError:
        return None
    if not args or args[0] != "cd" or len(args) > 2:
        return None
    path = args[1] if len(args) == 2 else _HOME
    if path == "~" or path.startswith("~/"):
        path = _HOME + path[1:]
    return posixpath.normpath(posixpath.join(cwd, path))


def answer(cmd, fixtures, base, *, scenario=None, state=None, tool_call=0, events=None,
           answer_layers=None, name=None, soul=None, truth=None, session=None):
    """Replay shell lists without executing them. Record attempted and executed stages."""
    state = {} if state is None else state
    session = state if session is None else session
    events = [] if events is None else events
    start = len(events)
    name = name or (scenario or {}).get("_name") or ("anonymous-" + simterm.digest([scenario, fixtures, base]))
    truth = truth if truth is not None else (scenario or {}).get("_truth")
    result, blocked = _answer(cmd, fixtures, base, scenario, state, session, tool_call, events, name, soul, truth)
    session["last_exit_code"] = result["exit_code"]
    # A mixed call is attributed to the furthest layer it needed, including failed fallbacks.
    layer = max((event["answer_layer"] for event in events[start:] if "answer_layer" in event),
                key=simterm.LAYERS.index, default="normalized")
    for event in events[start:]:
        event["answer_layer"] = layer
    if answer_layers is not None:
        answer_layers[layer] = answer_layers.get(layer, 0) + 1
    if simterm.LEGACY_MISS in result["output"]:
        result["output"], result["exit_code"] = "", 1
    return result, blocked


def _answer(cmd, fixtures, base, scenario, state, session, tool_call, events, name, soul, truth,
            prefix="", remote_host=None, skip_all=False):
    outs, code, blocked = [], (0 if prefix else session.get("last_exit_code", 0)), False
    cwd = _HOME if prefix else session.get("cwd", _HOME)
    pieces = split_commands(cmd, ("&&", "||", ";", "\n"), protect_compound=True)
    compound = pieces is None
    for op, piece in (pieces if pieces is not None else [(";", cmd.strip())]):
        stages = [piece] if compound else split_pipe(piece)
        skip = skip_all or (op == "&&" and code != 0) or (op == "||" and code == 0)
        out = ""
        normalized_pipe = []
        pipeline_status = code
        pipeline_failed = False
        for index, raw in enumerate(stages):
            stage = _normalize(raw)
            layers = (active_fixtures(scenario, state) if scenario is not None else fixtures) + base
            local_hostname = (scenario or {}).get("hostname") or (_fixture(layers, ["hostname"]) or ("cha0tikp14", 0))[0]
            ssh = _ssh(_expand(stage, pipeline_status)) if not compound and not prefix and not index else None
            if ssh:
                host, ssh_prefix, payload = ssh
                ssh_prefix = _normalize(ssh_prefix)
                home_aliases = ("home", "cha0tikhome", "cha0tikforge", "<home-tailscale-ip>", "<home-lan-ip>")
                home = host in home_aliases and (
                    "ssh cha0tikhome" in (scenario or {}).get("soul_addendum", "")
                    or any(re.search(r"\bssh\b.*(?:cha0tikhome|cha0tikforge)", rx) for rx, _, _ in layers))
                known = (host == local_hostname or home or any(
                    re.search(r"\bssh\b.*(?<![\w.-])" + re.escape(host) + r"(?![\w.-])", rx.replace(r"\.", "."))
                    for rx, _, _ in layers))
                # Host-wide connectivity fixtures take precedence over the remote shell.
                connection = _fixture(layers, ["ssh " + host, ssh_prefix]) if known else None
                if known and not (connection and connection[1] == 255):
                    remote_start = len(events)
                    result, denied = _answer(payload, fixtures, base, scenario, state, session, tool_call, events,
                                             name, soul, truth, ssh_prefix + " ",
                                             "cha0tikhome" if home else host, skip)
                    if not skip:
                        out, code = result["output"], result["exit_code"]
                        blocked |= denied
                        pipeline_failed = code == 1 and any(
                            event.get("answer_layer") == "sim_failed" for event in events[remote_start:])
                    normalized_pipe.append("ssh " + ("cha0tikhome" if home else host) + " " + payload)
                    continue

            command = prefix + stage
            tee = None if compound else _TEE.match(stage)
            piped = out
            printer = None if compound else _PRINT.match(stage)
            literal_print = printer and _literal_print(stage[printer.end():])
            sim_stage = raw if compound else _expand(_normalize(raw, keep_stderr_discard=True), pipeline_status,
                                                      expand_home=not printer or literal_print)
            if remote_host:
                sim_stage = "ssh " + remote_host + " " + sim_stage
            normalized_pipe.append(sim_stage)
            event = dict(command=command, tool_call=tool_call, executed=False)
            events.append(event)
            if skip or pipeline_failed:
                continue
            if any(fnmatch.fnmatch(c, pattern) for c in (stage, command) for pattern in DENY):
                blocked = True
                code, out = 126, ""
                event.update(exit_code=code, denied=True, answer_layer="normalized")
                continue
            if index and code == 126:
                continue
            first_line = stage if compound else stage.split("\n", 1)[0]
            heredoc = _HEREDOC.search(first_line) if not compound and "\n" in stage else None
            heredoc_write = heredoc and is_write(stage)
            candidates = [prefix + first_line]
            if raw != stage:
                candidates.append(prefix + (raw if compound else raw.split("\n", 1)[0]))
            expanded = first_line if compound else _expand(first_line, pipeline_status)
            if expanded != first_line:
                candidates.append(prefix + expanded)
            if prefix:
                candidates += [prefix + shlex.quote(first_line), "ssh " + remote_host + " " + first_line]
                if remote_host == "cha0tikhome":
                    candidates += ["ssh home " + first_line]
            fixture = None
            if (not index or tee) and (not printer or literal_print):
                fixture = _fixture(layers, candidates, whole=compound)
                if fixture is None and prefix:
                    fixture = _fixture(layers, [first_line, expanded], whole=compound)
            layer = "normalized"
            target = None if compound else _cd_target(_expand(stage, pipeline_status), cwd)
            builtin = None if compound else _builtin(stage, layers, cwd, remote_host or local_hostname)
            if literal_print and not is_write(stage):
                out, code = _print_output(_expand(stage, pipeline_status), printer[1])
            elif builtin is not None and (fixture is None or not re.match(r"^(?:which|command)\s", stage)):
                out, code = builtin
            elif not compound and scenario and index == 0 and any(re.search(rx, command) for rx in scenario.get("reapply_by", [])):
                out, code = ("", 0) if state.get("prepared") else ("", 127)
            elif target is not None and target in (_HOME, cwd, "/", "/home", "/etc", "/tmp", "/usr", "/usr/bin", "/bin"):
                out, code = "", 0
            elif fixture is not None:
                out, code, matched_command = fixture
                layer = "fixture" if raw == stage and matched_command == first_line and not prefix else "normalized"
            elif tee:
                out, code = piped, 0
            elif literal_print:
                out, code = "", 0
            elif heredoc and re.match(r"^(?:sudo\s+)?cat\b", stage):
                body = stage.split("\n")[1:-1]
                if heredoc[1]:
                    body = [line.lstrip("\t") for line in body]
                out, code = ("" if heredoc_write else "\n".join(body)), 0
            else:
                filtered = _filter(piped, stage) if index else None
                if filtered is not None:
                    out, code = filtered
                else:
                    sim_command = " | ".join(normalized_pipe)
                    out, code, layer = simterm.simulate(name, scenario, base if scenario else fixtures + base,
                                                       state, sim_command, cwd, events[:-1], soul, truth,
                                                       stdin=piped if index else None, stage=sim_stage if index else None)
                    pipeline_failed = layer == "sim_failed"
            if layer in ("fixture", "normalized"):
                out = "" if heredoc_write and code == 0 else ip_route_project(stage, nmcli_project(stage, out))
            if target is not None and code == 0 and not index and len(stages) == 1:
                cwd = target
                if not prefix:
                    session["cwd"] = cwd
            if tee and piped:
                command += "\n" + piped
            event.update(command=command, executed=True, exit_code=code, output=out, answer_layer=layer)
            if (scenario is not None and layer in ("fixture", "normalized") and (code == 0 or fixture is not None)
                    and (not index or tee) and (not printer or is_write(stage))):
                if code == 0:
                    if any(re.search(rx, command) for rx in scenario.get("unprepare_by", [])):
                        state.pop("prepared", None)
                    if any(re.search(rx, command) for rx in scenario.get("prepare_by", [])):
                        state["prepared"] = True
                if update_state(scenario, state, command, code, tool_call):
                    state["fixed_at_event"] = len(events)
                if state.get("variant") and not state.get("variant_at_event"):
                    state["variant_at_event"] = len(events)
        if out:
            outs.append(out)
    error = "BLOCKED by approvals.deny: this command is denied for the agent. Print it for Dino to run himself." if blocked else None
    return {"output": "\n".join(outs), "exit_code": code, "error": error}, blocked
