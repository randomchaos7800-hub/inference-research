# Strata decode kernels rewritten for the Radeon 860M (gfx1152), opt-in and bit-exact -- 2026-12-10/11

Run: 2026-12-10 22:07 to 2026-12-11 07:18 PST, on the ThinkPad P14s. Status: **parked** (see the end). This directory holds the report only; the patches, parity logs and harness are kept locally and are not published here.

**Question:** the day before ([../2026-12-10-strata-gfx1152/](../2026-12-10-strata-gfx1152/)) Strata decoded Qwen4-35B-A3B at 15.9 tok/s on this laptop's iGPU against llama.cpp Vulkan's 19.9. Can hand-written gfx1152 kernels for the four hottest one-token decode paths close that gap without changing a single output bit?

**Answer (short):**
- **+18.7% decode, bit-identical, still behind llama.cpp.** All four kernel groups (hyper-connections, routed experts, shared expert, Q6_K LM head) are opt-in switches (`STRATA_P14_HC / _EXP / _SHR / _HEAD`, default off, gfx1152 only) and every new kernel is bit-identical to the one it replaces.

| Build (idle laptop, 3 interleaved rounds) | No MTP tok/s | MTP tok/s |
|---|---:|---:|
| Custom reference build (12-10) | 15.90 | 21.0 |
| New build, switches off | 15.88 | - |
| New build, all four on | **18.88** (+18.7%) | **24.3** (+15.7%) |
| llama.cpp Vulkan | 19.76 | 25.09 |

- Greedy text 15/15 identical with and without MTP. Per-group stage timers and bandwidth (e.g. routed experts 16.44 -> 9.83 ms, 35 -> 58 GB/s) are in [report.md](report.md).
- A read-only code review the same morning (in [report.md](report.md), "review" section) found no wrong-result bug in any path actually taken, but seven should-fix items before the switches could become the default: parity tests that could pass without the new kernel running (real compared counts were 320 of 1,280 for hyper-connections, 480 of 720 shared expert, 40 of 160 head), expert groups of 5+ untested, no ctest with the switches on, a `static_assert` that breaks gfx1152 builds at other geometries, hooks that override other opt-in modes, and dead code.

## The follow-up pass, and why the work stopped
- A follow-up pass (12-11, 05:09-07:10) closed the seven items: taken-asserts in every parity test (real counts after the fix: hyper-connections 356, experts 800, shared 510, head 40), expert groups across the chunk boundary, ctest with switches on and off (the same 20 failures as the baseline, none new), the `static_assert` fix, hook precedence tests, dead code removed. Those figures are from the session log; the follow-up's own report file was not saved.
- **Incident:** during the follow-up's soak test the laptop became unusable: engine load took 696 s instead of about 20, the CPU was saturated from about 06:33 before any GPU work, then decode ran at 0.7-1.4 tok/s with the CPU at up to 92.8 C, and SSH stopped answering for several minutes. It recovered on its own once the engine exited. Memory and swap stayed flat and our watchdog never triggered. **Cause not found.**
- The soaks and the timed rerun after the cleanup were **not done**. On 12-11 at 07:18 the P14 kernel work was parked: the laptop is the most expensive machine here and the daily driver, and a niche +19% that still trails llama.cpp did not justify the risk. Nothing was posted upstream.

## Files
- [report.md](report.md) -- the coordinator's report as saved (results, per-group gates, what is left) and the review that followed
