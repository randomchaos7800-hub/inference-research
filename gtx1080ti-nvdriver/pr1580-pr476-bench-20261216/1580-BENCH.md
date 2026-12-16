# nvdriver PR #1580 — CUDA event/sync smoke on 2x GTX 1080 Ti (cha0tikbench)

Date: 2026-12-16, 07:05–07:14 PT. Three swap sessions (v1, v2, v3), every one ended back on production.
Raw logs: `~/work/stack-cr-backlog/1580-bench-logs/` (on bench: `~/test-1580/`).

## Build

| | |
|---|---|
| Source | `/home/dino/work/nvdriver-review1580`, branch review-1580 |
| Head tested | `64e26bbf1e74c258247993cf4f616f1f90bf0e3b` (re-fetched `pull/1580/head` at 07:02: unchanged) |
| PR base | merge of upstream master `77a2df42` |
| Built on | cha0tikhome, `make modules KERNEL_UNAME=7.3.6-2-default KERNEL_SOURCES=$KS KERNEL_OUTPUT=$KS-obj/x86_64/default`, KS = `~/work/kbuild/validation-sysroot/usr/src/linux-7.3.6-2`; `check_kernel_module.py` passed |
| sha256 | `ea4a042a5442ef0fd9a6d26db532e1c520faecc794ba74395aafa21e6c6e2a9e  nvidia_rs.ko` |
| build-id | `c7a4bae3b21005f30a115b35b92160325a95c238`, srcversion `84DC4F0A3C572F85630EBDC` |
| vermagic | `7.3.6-2-default SMP preempt mod_unload modversions` (matches the bench kernel) |

Production for comparison: build-id `3cc7b59e2148b303a0916675ad0eb4ac8737725b` (candidate-20261214b, head 29b75aa6e on reserve-neon c47cf337e). **This is not upstream master.**

## Parameters

- Used: `runtime_engines=1 pci_target=* driver_version=580.178.04 gp10x_fan_pmu=1 gp10x_mclk_p0=3 gp10x_boost3=1`
- **Dropped: `gp102_cold_post=1`.** It isn't a module parameter in the 1580 build (`modinfo -p` doesn't list it, and insmod would reject it). Both cards were already warm-POSTed by production, so dropping it is harmless here.
- `gp102_events` = 3 (default) on both 1580 and production, so the non-stall and GR-stall MSI paths were active in both.
- The load dmesg showed no unknown or ignored parameters.

## Safety gates

- Before every GPU touch: taint stayed at the baseline 12288 (O+E only), with no D-state `nv_open_q`/`nvidia` threads.
- Every CUDA command ran under `timeout -k 5`. There were no timeouts, hangs, or query-deadline (5 s) trips.
- No sysfs PCI resets and no reboots. All unbind and rmmod steps returned rc=0.

## Tests on the 1580 module

### 1. smoke.py: matmul + peer copy (both cards)

| run | card0 rel_err | card1 rel_err | peer access | peer copy 0→1, 256 MiB ×5 |
|---|---|---|---|---|
| 1580 v1 | 8.43e-07 PASS | 9.19e-07 PASS | True/True | **1.58 GB/s**, byte-exact |
| 1580 v2 (×2) | 7.55e-07 / 7.39e-07 | 8.14e-07 / 8.77e-07 | True/True | **1.58 / 1.58 GB/s**, byte-exact |
| prod (v1, v2) | 8.01e-07 / 9.64e-07 | 8.76e-07 / 8.42e-07 | True/True | **6.27 / 6.27 GB/s**, byte-exact |
| prod 12-14 (cand2-ab) | | | | 6.24 / 6.27 GB/s |

Peer copy is correct on 1580 but about 4x slower, and the result repeats exactly. The cause isn't established. Production carries our own branch work, so this may be the upstream-master baseline rather than anything #1580 changed (see Caveats).

### 2. events.py: event/sync stress (`~/test-1580/events.py`)

For each card the script uses two streams. Every iteration runs a producer on s1 (`_sleep` then `x += 1`), records an event, and makes s2 `wait_event` on it. s2 then reads `x*2`, writes `sum` into a device buffer, and records an event. s1 waits on that event (back-pressure). The host then either polls `event.query()` or calls `synchronize()`.

There are two variants:
- **spin**: default events. The host alternates `query()` polling and `synchronize()`.
- **blocking**: `Event(blocking=True)`, so `synchronize()` sleeps on the driver's event notification. This is the path that exercises the non-stall MSI change.

The cross-card variant runs the producer on card 0. Card 1's stream waits on card 0's event, copies the tensor peer-to-peer, and computes. Card 0 then waits on card 1's event before its next write.

Each phase runs 2000 iterations. Results are checked exactly at the end (integer-valued fp32), so a missed `wait_event` would show up as a stale value. `elapsed_time` is recorded on the producer span.

**v1 (20k-cycle sleep, about 18 µs of GPU work): not a real wait test.** Host launch overhead (about 100 µs) exceeded GPU time, so every event was already complete before the host waited (`query_polls max=0`). Results were identical on both drivers: p50 about 100 µs per card and about 122 µs cross-card, 0 mismatches. The only >1 ms iterations were iteration 0 (first-use setup) on both drivers. This stayed true after the 45 s load (`1580-postload`).

**v2/v3 (1.5M-cycle sleep, about 0.78 ms of GPU work): waits genuinely block.** `pending_at_wait` was 1979–2000 of 2000.

Correctness: **0 mismatches in every phase on every run, both drivers. No hangs. Cross-device `wait_event` worked natively on both.**

Blocking waits. Host µs per iteration, plus wake overhead (host wall minus the GPU e0→e2 span). Iteration 0 is excluded from p99.9/max where noted.

| run | phase | p50 | p99 | p99.9 | max (excl iter0) | >5 ms | >10 ms | wake ovh p50 / p99.9 |
|---|---|---|---|---|---|---|---|---|
| **1580 v2** | card0-blocking | 1080 | 1197 | 11946 | 84702 | – | 6 | 273 / 11157 |
| | card1-blocking | 1055 | 3480 | 64913 | 83732 | – | 9 | 264 / 64138 |
| | cross0to1-blocking | 1072 | 4905 | 60839 | 82654 | – | 9 | – |
| **1580 v3a** | card0-blocking | 1080 | 1214 | 12813 | 84628 | 7 | 5 | 272 / 12004 |
| | card1-blocking | 1045 | 3623 | 64353 | 88357 | 20 | 6 | 253 / 63566 |
| | cross0to1-blocking | 1054 | 5038 | 69790 | 89870 | 22 | 7 | – |
| **1580 v3b** | card0-blocking | 1059 | 1209 | 31469 | 78611 | 13 | 6 | 252 / 30676 |
| | card1-blocking | 1035 | 3375 | 58505 | 86543 | 14 | 7 | 248 / 57700 |
| | cross0to1-blocking | 1037 | 4457 | 68669 | 82954 | 18 | 8 | – |
| prod v2-before | card0 / card1 / cross | 1042 / 1018 / 1009 | 1145 / 1135 / 1105 | 1176 / 1176 / 1118 | 1193 / 1194 / 1125 | – | 0 / 0 / 0 | 239 / 353, 234 / 376 |
| prod v2-after | card0 / card1 / cross | 1036 / 1002 / 991 | 1158 / 1139 / 1103 | 1186 / 1176 / 1158 | 1189 / 1179 / 1171 | – | 0 / 0 / 0 | 237 / 363, 221 / 368 |
| prod v3-after | card0 / card1 / cross | 1031 / 1007 / 976 | 1116 / 1108 / 1084 | 1147 / 1191 / 1159 | 1150 / 1254 / 1174 | 0 / 0 / 0* | 0 / 0 / 0* | 232 / 336, 210 / 343 |

\* prod v3 cross had one 43 ms iteration, at iteration 0 (setup), and nothing else.

Spin waits (query polling and default synchronize) were **identical on both drivers**: p50 about 800–827 µs, p99.9 ≤ 1 ms, no steady-state >1 ms iterations except one 2.4 ms on prod v2-after, and spin wake overhead p50 21–24 µs on both.

**Finding: the blocking (interrupt-driven) event wait on 1580 has a long-latency tail that production doesn't. It reproduced in 3 of 3 runs, on both cards and cross-card.**
- About 5–22 stalls per 2000 waits land at 5.0–5.7 ms. The clustering looks like a fallback timer or poll tick picking up a wake the interrupt didn't deliver.
- Every run also has a few stalls of 78–90 ms, often split across two consecutive iterations that sum to about 85–89 ms. Examples: 1346/1347 = 48.3 + 37.1 ms; 1557/1558 = 52.7 + 31.5 ms; 1429/1430 = 20.7 + 68.7 ms. The full outlier lists are in `v3-1580-events-*.out` (JSON `outliers_gt5ms`).
- The median blocking wake overhead is also slightly higher: 248–273 µs on 1580 against 210–239 µs on production.
- Throughput isn't affected, and no event was lost permanently: every wait completed and every value was correct.

### 3. 45 s two-card load (1580, v1 session)

- card0 8.98 TFLOPS (370 sgemm 8192³ in 45.3 s); card1 9.01 TFLOPS (370 in 45.2 s); rc 0/0.
- Production reference (12-14): 8.96 / 9.17 TFLOPS (card1 ran 380 iterations on production vs 370 here, roughly −2%, within the run-to-run spread seen on 12-14).
- hw() at t=45: card01 gpc 1582 MHz, mem 5508, 850 mV, 261 W, 77 C, pwm 105; card02 gpc 1594, mem 5508, 812 mV, 242 W, 71 C, pwm 79.
- Card01 stepped 1594 → 1582 at t=35 as it reached 75 C. Idle+8 s: both at 607/405 MHz, 27–28 W, so P8 came back.
- events.py run right after the load: no change from before it.

### 4. dmesg / kernel log

- The `dmesg | tail -n +LINE` slices in the run logs are **incomplete**. The ring buffer was full (8017 lines), so line offsets shifted. I recaptured the kernel log by time window with `journalctl -k` into `journal-k-v1/v2/v3.txt`.
- Grep `oops|bug:|xid|warn|error|fault|timed out|retire` over all three windows found **one hit per load, a false positive**: "UVM bridge PMA window is disabled by **de-fault** (fail-closed)", an informational notice.
- No oops, BUG, Xid, warning, error, fault, timeout or retire on either driver.
- `gp102 events` on/off/first-post lines are present for both cards on both drivers (`gp102-events-counters.txt`). The off line prints interrupts and posts per session. Per events run, 1580 and production take about the same number of MSIs, about 6000 per card (1580 v2: 6038 / 5984 posts card0, 6050 / 5980 card1; prod v2-after session: 6033 / 6007, 6109 / 6064).
- The 1580 v1 session, which included the 45 s load, shows a bigger gap between interrupts and posts: card0 15963 / 14408, card1 12029 / 11258. I haven't interpreted this.

## Final state (07:15 PT)

- Loaded build-id `3cc7b59e2148b303a0916675ad0eb4ac8737725b` (production), srcversion 56C69D1AD6A2808576C1C60.
- Tainted 12288 (baseline), no D-state threads.
- `bench-gpu status`: serving qwen4 on strata (card 1, port 8040), llama-qwen4.service active.
- `http://10.0.0.20:8040/health`: `{"status": "ok", ... "loaded": true}`.
- Qwen4 downtime: three windows of about 2–2.5 min each (07:05:48–07:08:10, 07:09:47–07:11:45, 07:12:33–07:14:24).

## Caveats for the reply

1. **The comparison is not a clean A/B of the #1580 diff.** The baseline is our production candidate-b, not upstream master `77a2df42`. Both the blocking-wait tail and the 4x peer-copy gap could already exist in upstream master and not come from `owns_gpu` / `merge_unposted_os_mask`. To attribute them to #1580 we'd need one more swap with a control build of upstream master 77a2df42, using the same events.py v3 (`events.py TAG 2000 1500000`) and smoke.py. This wasn't run.
2. The v1 event numbers (short GPU work) don't exercise blocking waits. Only v2/v3 do.
3. The `events.py` in the logs dir is the final v3 version. v1 ran without the configurable sleep, `pending_at_wait`, wake-overhead and `outliers_gt5ms` fields, with an otherwise identical workload. v2 ran without `outliers_gt5ms`.

## Control: master 77a2df42

Session 07:19:11–07:22:28 PT: one `bench-gpu take`, then production baseline → master 77a2df42 → #476 topo → production. Logs: `1580-bench-logs/control/`.

**Build:** a new detached worktree `/home/dino/work/nvdriver-master77` at `77a2df4222ddd7a111e189825c288839ee9c4c89`, the merge-base #1580 sits on, built with the same make for 7.3.6-2.
- sha256 `d8ab5069f0e178791aefbdfaf49fde018799f746246927dcd3bd376c894c162a`
- build-id `a913caa31adf4cfd22478e81a5a4b89104289e5c`, srcversion F264E83D96591A01E682940
- vermagic `7.3.6-2-default SMP preempt mod_unload modversions`

**Params:** used `runtime_engines=1 pci_target=* driver_version=580.178.04`. Dropped as unknown to master: `gp10x_fan_pmu`, `gp10x_mclk_p0`, `gp10x_boost3`, `gp102_cold_post`. Master also has **no `gp102_events` parameter**, and its source has no `gp102_events.rs` at all (checked with `git ls-tree`/`git grep` at 77a2df42). **The GP102 MSI non-stall event path doesn't exist on master; #1580 brings it in.**

**Result: master can't run CUDA on the 1080 Ti, so no master baseline exists for the event or peer-copy numbers.**
- The module loads and binds both cards cleanly ("runtime engines armed for first open"). But every CUDA open, 5 of 5 (smoke ×2, events ×3), fails fast with `RuntimeError: CUDA error: CUDA-capable device(s) is/are busy or unavailable`. None hung and none timed out.
- The kernel log shows `rt RM_CONTROL cmd=0xa06c0101 status=0x65` once per card per open, 10 times in total. That's the channel-group schedule control, so the CUDA context never gets a running channel.
- That control never appears under production or #476. `cmd=0x2080012f status=0x56` also appears, but it's harmless noise.
- Hwmon on master shows only gpc 360 MHz, mem 1251 MHz, 830 mV and T; no power or pwm.
- Unload of master was clean (rc=0). No oops, Xid, warning or taint.

**Same-session production baseline**, events.py 2000 iterations with 1.5M-cycle sleeps:
- blocking card0 / card1 / cross p50 = 1040 / 1033 / 1026 µs; max 1206 / 1779 / 1159 µs; **0 waits >5 ms**; wake overhead p50 242 / 248 µs.
- Spin p50 888 / 791 / 813 µs. Peer copy after restore 6.27 GB/s.
- This matches the earlier production runs.

**Peer copy is attributed by the #476 run:** #476 (40cc1f174, an older-master base with GP102 runtime work but not our production branch) gives **1.58 GB/s twice**, the same as #1580. So the 4x gap is a production-branch improvement that #1580 and #476 don't carry, **not a #1580 regression**.

### Three-way comparison

| | production 3cc7b59e | master 77a2df42 | #1580 64e26bbf |
|---|---|---|---|
| GP102 CUDA open | works | **fails** (`0xa06c0101` → 0x65, "busy or unavailable") | works |
| `gp102_events` (MSI non-stall) | present, =3 | **absent from source** | present, =3 |
| smoke matmul | PASS | n/a (no CUDA) | PASS |
| peer copy 0→1, 256 MiB | 6.27 GB/s (×5 runs) | n/a | 1.58 GB/s (×3); #476 also 1.58 |
| event correctness (12k checks/run) | 0 mismatches | n/a | 0 mismatches |
| spin waits p50 / steady max | 790–890 µs / ≤1.0 ms | n/a | 796–827 µs / ≤1.0 ms |
| blocking waits p50 | 976–1042 µs | n/a | 1035–1080 µs |
| blocking wake overhead p50 | 210–248 µs | n/a | 248–273 µs |
| blocking waits >5 ms per 2000 (steady) | **0** (5 runs × 3 phases) | n/a | **5–22** (3 runs × 3 phases) |
| blocking worst wait | 1.25 ms (1.78 ms in control) | n/a | **78–90 ms** |
| 45 s load TFLOPS | 8.96 / 9.17 (12-14) | n/a | 8.98 / 9.01 |
| kernel log | clean | clean (except the CUDA-open control failure) | clean |

**Conclusion for the reply:** the blocking-wait stalls can't be checked against upstream master, because master has no GP102 CUDA path and no `gp102_events`. They are specific to the event path as it ships in #1580. Production carries its own `gp102_events` (from our branch) and shows none of the stalls, so the closest attributable comparison is #1580's `gp102_events` against production's. The peer-copy gap is not #1580's fault: #476 shows the same 1.58 GB/s.
