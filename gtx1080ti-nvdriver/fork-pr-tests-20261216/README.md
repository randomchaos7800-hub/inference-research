# Fork PR tests on 2x GTX 1080 Ti, 2026-12-16

Outside PRs against our `gp102-on-332` branch (randomchaos7800-hub/nvdriver), base `fd1cabd4` (#545 on #332). Bare metal, kernel 7.3.6-2-default, 3 load / CUDA / unload cycles per build, base control in the same session. Full reports: `FORK-5-8-REVIEW.md`, `FORK-9-REVIEW.md`, `FORK-6-RERUN.md`. Logs, scripts and gate results are next to them.

| PR | head | host gate | bench (both cards) | verdict posted |
|---|---|---|---|---|
| #6 her2604d, SEC2 reset/unload preamble | `ca53f1e2` | pass | 0/3 cycles; `reset_falcon(SEC2)` -110 at load; base recovered fine | request changes |
| #6 (rework) | `ba70e37c` | pass (9/9, 262 kernel unit) | 0/3; then SEC2 `+0x3c4` RESET_ALLOWED stayed clear (0x77 -> 0x67), base and production also failed until a reboot | request changes |
| #5 her2604d, GP106 clock path | `8dc7d2e` | pass | n/a on GP102 (stacked with #6, fails at #6's step) | request changes (small) |
| #7 her2604d, PROM fallback | `52ae34d` | pass | n/a on GP102 | request changes |
| #8 forkymcforkface, P4 matched-guest harness | `9e001d6` | pass | offline only (no P4 here) | approve after CodeRabbit |
| #9 forkymcforkface, P4 cold POST in signed gate | `0d637a0` | pass (9/9) | 3/3 clean, same as base (GP102 never reaches the gate) | approve after CodeRabbit |

Failures included, on purpose:
- My first guess for #6 (RESET_ALLOWED already clear at load) was wrong; the diagnostic reads show it is set on a healthy card and cleared by the new load sequence. Which write clears it is not pinned yet.
- Our own bench helper `restore_prod` skipped reloading production when the driver was already unloaded, which stretched Qwen4 downtime (18:26 to 18:39 PT including the reboot). Fixed the same day.
- Stacking #5 + #7 doesn't build (duplicate `use nv_rs_core::le;`) until one line is dropped.

No NVIDIA binaries, firmware or register dumps beyond the named SEC2 words are included.
