#!/usr/bin/env python3
# CUDA event/sync stress for nvdriver PR #1580 (gp102_events non-stall path).
# usage: events.py TAG [iters]
# Phases per card: spin (default events; alternates query() polling and synchronize()),
#                  blocking (Event(blocking=True): synchronize() sleeps on the RM non-stall notify).
# Cross-card: card0 stream produces, card1 stream waits on card0's event, copies, computes.
# Correctness: every iteration writes y.sum() into a device buffer; checked exactly at the end
# (values are small integers, exact in fp32). A missed wait_event shows as a stale value.
import sys, time, json, statistics, torch

TAG = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
SLEEP = int(sys.argv[3]) if len(sys.argv) > 3 else 20000  # torch.cuda._sleep cycles before the producer write
HANG_S = 5.0           # query() poll deadline
E = 1024
base = torch.arange(E, dtype=torch.float32)
res = {"tag": TAG, "iters": N, "sleep_cycles": SLEEP, "torch": torch.__version__, "phases": {}}
ok = True
PEND = 0

def pct(v, p):
    v = sorted(v); return v[min(len(v) - 1, int(round(p / 100 * (len(v) - 1))))]

def summ(name, host_us, gpu_ms, polls, bad, extra=None, pending=None, ovh=None):
    global ok
    st = host_us[1:]
    d = {"n": len(host_us), "mismatches": bad,
         "host_us_p50": round(pct(host_us, 50), 1), "p90": round(pct(host_us, 90), 1),
         "p99": round(pct(host_us, 99), 1), "p99.9": round(pct(host_us, 99.9), 1),
         "max": round(max(host_us), 1), "mean": round(statistics.mean(host_us), 1),
         "gt1ms": sum(x > 1000 for x in host_us), "gt10ms": sum(x > 10000 for x in host_us),
         "gt100ms": sum(x > 100000 for x in host_us)}
    d["steady_excl_iter0"] = {"p50": round(pct(st, 50), 1), "p99": round(pct(st, 99), 1), "p99.9": round(pct(st, 99.9), 1), "max": round(max(st), 1), "gt1ms": sum(x > 1000 for x in st)}
    if pending is not None: d["pending_at_wait"] = pending
    if ovh:
        o = ovh[1:]; d["wake_overhead_us"] = {"p50": round(pct(o, 50), 1), "p99": round(pct(o, 99), 1), "p99.9": round(pct(o, 99.9), 1), "max": round(max(o), 1)}
    if gpu_ms:
        d["gpu_elapsed_ms_p50"] = round(pct(gpu_ms, 50), 4); d["gpu_elapsed_ms_max"] = round(max(gpu_ms), 4)
    if polls:
        d["query_polls_p50"] = pct(polls, 50); d["query_polls_max"] = max(polls)
    if extra: d.update(extra)
    d["outliers_gt5ms"] = [(i, round(x, 1)) for i, x in enumerate(host_us) if x > 5000]
    worst = sorted(range(len(host_us)), key=lambda i: -host_us[i])[:5]
    d["worst_iters"] = [(i, round(host_us[i], 1)) for i in worst]
    res["phases"][name] = d
    if bad: ok = False
    print(f"[{TAG}] {name}: n={d['n']} mism={bad} host_us p50={d['host_us_p50']} p99={d['p99']} "
          f"p99.9={d['p99.9']} max={d['max']} >1ms={d['gt1ms']} >10ms={d['gt10ms']} >100ms={d['gt100ms']}"
          + (f" gpu_ms p50={d['gpu_elapsed_ms_p50']}" if gpu_ms else "")
          + (f" polls p50={d['query_polls_p50']} max={d['query_polls_max']}" if polls else "")
          + f" | steady p50={d['steady_excl_iter0']['p50']} p99.9={d['steady_excl_iter0']['p99.9']} max={d['steady_excl_iter0']['max']}"
          + (f" pending_at_wait={pending}/{len(host_us)}" if pending is not None else "")
          + (f" wake_ovh_us p50={d['wake_overhead_us']['p50']} p99={d['wake_overhead_us']['p99']} p99.9={d['wake_overhead_us']['p99.9']} max={d['wake_overhead_us']['max']}" if ovh else ""), flush=True)

def wait_done(ev, mode, polls):
    global PEND
    if not ev.query(): PEND += 1
    if mode == "query":
        n = 0; t = time.perf_counter()
        while not ev.query():
            n += 1
            if time.perf_counter() - t > HANG_S:
                print(f"[{TAG}] HANG: event.query() not true after {HANG_S}s", flush=True); sys.exit(3)
        polls.append(n)
    else:
        ev.synchronize()

def per_card(d, blocking):
    name = f"card{d}-{'blocking' if blocking else 'spin'}"
    torch.cuda.set_device(d)
    s1 = torch.cuda.Stream(d); s2 = torch.cuda.Stream(d)
    x = base.to(d); out = torch.zeros(N, device=d)
    ev = lambda: torch.cuda.Event(enable_timing=True, blocking=blocking)
    torch.cuda.synchronize(d)
    host, gpu, polls, ovh = [], [], [], []
    global PEND; PEND = 0
    for i in range(N):
        e0, e1, e2 = ev(), ev(), ev()
        t = time.perf_counter()
        with torch.cuda.stream(s1):
            e0.record(s1); torch.cuda._sleep(SLEEP); x.add_(1); e1.record(s1)
        s2.wait_event(e1)                      # cross-stream wait
        with torch.cuda.stream(s2):
            y = x * 2; out[i] = y.sum(); e2.record(s2)
        s1.wait_event(e2)                      # next producer write must not overtake this read
        mode = "sync" if (blocking or i % 2) else "query"
        wait_done(e2, mode, polls)
        host.append((time.perf_counter() - t) * 1e6)
        gpu.append(e0.elapsed_time(e1))        # producer span on s1
        ovh.append(host[-1] - 1000 * e0.elapsed_time(e2))  # host wall minus GPU span e0->e2 = launch + wake overhead
    torch.cuda.synchronize(d)
    got = out.cpu(); exp = torch.tensor([2 * (base.sum().item() + (i + 1) * E) for i in range(N)])
    bad = int((got != exp).sum().item())
    final_ok = torch.equal(x.cpu(), base + N)
    if not final_ok: bad += 1
    summ(name, host, gpu, polls, bad, pending=PEND, ovh=ovh)

def cross_card(blocking):
    name = f"cross0to1-{'blocking' if blocking else 'spin'}"
    p0 = torch.cuda.Stream(0); p1 = torch.cuda.Stream(1)
    x0 = base.to(0); x1 = torch.empty(E, device=1); out = torch.zeros(N, device=1)
    torch.cuda.synchronize(0); torch.cuda.synchronize(1)
    host, polls = [], []; cross_dev_wait = True
    global PEND; PEND = 0
    for i in range(N):
        e0 = torch.cuda.Event(blocking=blocking); e1 = torch.cuda.Event(blocking=blocking)
        t = time.perf_counter()
        with torch.cuda.device(0), torch.cuda.stream(p0):
            torch.cuda._sleep(SLEEP); x0.add_(1); e0.record(p0)
        with torch.cuda.device(1):
            try:
                p1.wait_event(e0)              # card1 stream waits on card0's event
            except RuntimeError as ex:
                if cross_dev_wait: print(f"[{TAG}] cross-device wait_event unsupported ({ex}); host sync fallback", flush=True)
                cross_dev_wait = False; e0.synchronize()
            with torch.cuda.stream(p1):
                x1.copy_(x0, non_blocking=True); out[i] = (x1 * 2).sum(); e1.record(p1)
        with torch.cuda.device(0):
            p0.wait_event(e1)                  # card0 must not overwrite x0 before card1 copied it
        mode = "sync" if (blocking or i % 2) else "query"
        wait_done(e1, mode, polls)
        host.append((time.perf_counter() - t) * 1e6)
    torch.cuda.synchronize(0); torch.cuda.synchronize(1)
    got = out.cpu(); exp = torch.tensor([2 * (base.sum().item() + (i + 1) * E) for i in range(N)])
    bad = int((got != exp).sum().item())
    summ(name, host, None, polls, bad, {"cross_device_wait_event": cross_dev_wait}, pending=PEND)

t0 = time.time()
nd = torch.cuda.device_count()
print(f"[{TAG}] torch {torch.__version__} devices {nd}", flush=True)
for d in range(nd):
    # warmup
    torch.cuda.set_device(d); a = torch.ones(E, device=d); torch.cuda._sleep(1000); torch.cuda.synchronize(d)
    per_card(d, False); per_card(d, True)
if nd >= 2:
    cross_card(False); cross_card(True)
res["wall_s"] = round(time.time() - t0, 1); res["pass"] = ok
print(f"[{TAG}] EVENTS {'PASS' if ok else 'FAIL'} wall={res['wall_s']}s", flush=True)
print("JSON " + json.dumps(res), flush=True)
sys.exit(0 if ok else 1)
