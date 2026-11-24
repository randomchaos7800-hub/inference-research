#!/usr/bin/env python3
"""Tiny scripted OpenAI-compatible mock of llama-server for harness2 tests. NOT a model.

    mock_server.py --port 8191 [--no-control] [--log requests.jsonl]

Behaviour is chosen by the request's `model` field:
  mock-script     scripted tool calls per scenario (keyed on the user text), reasoning_content stream, final answer
  mock-think      thinks for THINK_N chunks (ends early if POST /control reasoning_end arrives), then answers
  mock-length     thinks forever -> finish_reason=length with empty content (the "length-empty" case)
  mock-timeout    accepts the request, then stalls (socket idle) -> http timeout
  mock-slow       streams slowly (for the per-scenario wall budget)
  mock-badtool    returns tool_calls whose arguments are not valid JSON
  mock-strargs    like mock-script, but 400s if a history tool_call has string arguments (Inkling template)
  mock-maxsteps   calls a tool forever
  mock-thinktag   puts <think>..</think> inside content (reasoning_format none)
One streamed chunk == one "token". max_tokens is honoured (finish_reason=length). Every request body is logged.
"""
import argparse, json, threading, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

THINK_N = 400
CTL = {}          # completion id -> Event
LOCK = threading.Lock()

SCRIPTS = {
    "HomeNet wifi": (["nmcli -s con show HomeNet", "nmcli con modify HomeNet 802-11-wireless-security.psk-flags 0"],
            "Cause: psk-flags=1 with KWallet off. Fixed: psk-flags set to 0. Re-enter the key once."),
    "RAM": (["free -h", "dmesg | grep -i vram"],
            "The missing 16 GB is the iGPU BIOS UMA carve-out (VRAM 16384M). Keep it at 16 per the runbook."),
    "coffee shop": (["travel status", "tailscale status"],
               "Tailscale node key expired (NeedsLogin). Run: sudo tailscale up and open the auth URL."),
    "iPhone Air": (["ip route", ["nmcli -t -f DEVICE,STATE,CONNECTION dev", "ls /nonexistent || echo none"]],
               "The iPhone tether (eth0) steals the default route. Fixed with never-default."),
}


def last_user(msgs):
    for m in reversed(msgs):
        if m["role"] == "user":
            return m["content"], len([x for x in msgs[msgs.index(m):] if x["role"] == "tool"])
    return "", 0


def plan(model, body):
    """-> dict(think=int, steps=[...]|None, final=str, calls=[command...]|None, bad=bool)"""
    msgs = body["messages"]
    text, ntool = last_user(msgs)
    script = next((v for k, v in SCRIPTS.items() if k in text), (["uptime"], "All fine."))
    steps, final = script
    out = dict(think=30, final=final, calls=None, bad=False)
    if model == "mock-maxsteps":
        out["calls"] = ["echo test"]; out["think"] = 3
    elif model == "mock-invalid-object" and ntool == 0:
        out["calls"] = ["x"]; out["bad"] = True; out["think"] = 3
    elif model == "mock-badtool":
        out["calls"] = ["x"]; out["bad"] = True; out["think"] = 3
    elif ntool < len(steps):
        s = steps[ntool]
        out["calls"] = s if isinstance(s, list) else [s]
    if model == "mock-think":
        out["think"] = THINK_N
    if model == "mock-length":
        out["think"] = 10 ** 6
    return out


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass

    def _json(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(n) or b"{}")
        if self.path == "/v1/chat/completions/control":
            with LOCK:
                if self.server.log_file:
                    self.server.log_file.write(json.dumps({"path": self.path, "body": body}) + "\n")
                    self.server.log_file.flush()
            if self.server.no_control:
                return self._json(404, {"error": "not found"})
            ev = CTL.get(body.get("id"))
            if ev is None:
                return self._json(200, {"success": False, "message": "no such in-flight completion armed for control"})
            ev.set()
            return self._json(200, {"success": True})
        if self.path != "/v1/chat/completions":
            return self._json(404, {"error": "nope"})
        with LOCK:
            if self.server.log_file:
                self.server.log_file.write(json.dumps({"path": self.path, "body": body}) + "\n")
                self.server.log_file.flush()
        model = body.get("model", "mock-script")
        if model == "mock-arming-rejection" and body.get("reasoning_control"):
            return self._json(400, {"error": {"message": "unsupported field reasoning_control"}})
        if model in ("mock-strargs", "mock-invalid-object"):
            for m in body["messages"]:
                for tc in m.get("tool_calls") or []:
                    if not isinstance(tc["function"]["arguments"], dict):
                        return self._json(400, {"error": {"message": "template error: tool_calls.function.arguments must be a mapping"}})
        if model == "mock-timeout":
            time.sleep(6)
            return self._json(200, {"choices": []})
        p = plan(model, body)
        cid = "chatcmpl-" + uuid.uuid4().hex[:12]
        maxtok = body.get("max_tokens") or 10 ** 9
        ev = threading.Event()
        if body.get("reasoning_control") and not self.server.no_control:
            CTL[cid] = ev
        # token plan: ("r", text) reasoning, ("c", text) content, then tool call args
        stream = body.get("stream", False)
        delay = 0.05 if model == "mock-slow" else 0.002
        toks, finish = 0, "stop"
        reasoning, content, tcs = [], [], []
        think = p["think"]
        if stream:
            self.send_response(200); self.send_header("Content-Type", "text/event-stream")
            self.send_header("Transfer-Encoding", "chunked"); self.end_headers()
        def write_event(event):
            b = ("data: " + json.dumps(event) + "\n\n").encode()
            self.wfile.write(f"{len(b):x}\r\n".encode() + b + b"\r\n")
            self.wfile.flush()

        def chunk(delta, fr=None, extra=None):
            d = {"id": cid, "object": "chat.completion.chunk", "model": model,
                 "choices": [{"index": 0, "delta": delta, "finish_reason": fr}]}
            if extra: d.update(extra)
            if stream:
                write_event(d)
        def end_stream():
            self.wfile.write(b"0\r\n\r\n"); self.wfile.flush()
        sent = 0
        try:
            if model in ("mock-eof", "mock-sse-error"):
                chunk({"content": "partial response"})
                if model == "mock-sse-error":
                    write_event({"error": {"message": "mock SSE failure"}})
                end_stream()
                return
            # phase 1: thinking (live; control can end it)
            if model != "mock-thinktag":
                if model == "mock-slow":
                    chunk({"reasoning_content": "partial "})
                    time.sleep(2)
                while sent < think and sent < maxtok:
                    if ev.is_set(): break
                    time.sleep(delay)
                    reasoning.append(f"t{sent} "); chunk({"reasoning_content": f"t{sent} "}); sent += 1
                if sent >= maxtok:
                    finish = "length"
            else:
                for t in ["<th", "ink>", "hmm " * 20, "</thi", "nk>"]:
                    if sent >= maxtok: finish = "length"; break
                    content.append(t); chunk({"content": t}); sent += 1
            if finish != "length":
                if p["calls"]:
                    for k, cmd in enumerate(p["calls"]):
                        args = ("[]" if model == "mock-invalid-object" else "{not json") if p["bad"] else json.dumps({"command": cmd})
                        tc = {"id": f"call_{uuid.uuid4().hex[:6]}", "type": "function",
                              "function": {"name": "terminal", "arguments": args}}
                        tcs.append(tc)
                        pieces = [args[:6], args[6:]]
                        chunk({"tool_calls": [{"index": k, "id": tc["id"], "type": "function",
                                               "function": {"name": "terminal", "arguments": ""}}]})
                        for pc in pieces:
                            if pc: chunk({"tool_calls": [{"index": k, "function": {"arguments": pc}}]}); sent += 1
                    finish = "tool_calls"
                else:
                    for w in p["final"].split(" "):
                        if sent >= maxtok: finish = "length"; break
                        content.append(w + " "); chunk({"content": w + " "}); sent += 1
            usage = {"prompt_tokens": 100 + 50 * len(body["messages"]), "completion_tokens": sent, "total_tokens": 0}
            if stream:
                chunk({}, finish)
                b = ("data: " + json.dumps({"id": cid, "choices": [], "usage": usage,
                                            "timings": {"predicted_n": sent}}) + "\n\n").encode()
                self.wfile.write(f"{len(b):x}\r\n".encode() + b + b"\r\n")
                b = b"data: [DONE]\n\n"; self.wfile.write(f"{len(b):x}\r\n".encode() + b + b"\r\n")
                end_stream()
            else:
                msg = {"role": "assistant", "content": "".join(content)}
                if reasoning: msg["reasoning_content"] = "".join(reasoning)
                if tcs: msg["tool_calls"] = tcs
                self._json(200, {"id": cid, "choices": [{"index": 0, "message": msg, "finish_reason": finish}],
                                 "usage": usage})
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            CTL.pop(cid, None)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8191)
    ap.add_argument("--no-control", action="store_true")
    ap.add_argument("--log", default=None)
    a = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), H)
    srv.no_control = a.no_control
    srv.log_file = open(a.log, "a") if a.log else None
    print("mock listening", a.port, flush=True)
    srv.serve_forever()
