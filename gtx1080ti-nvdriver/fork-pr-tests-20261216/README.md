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

## 2026-12-17: #6 rework `1681a46c` passes; our RESET_ALLOWED reading was wrong

Same bench, same procedure (`fork-6-retest-20261217/bench/fork6r3.sh`), 04:30 to 04:37 PT. Every module was a read-only notes build: the head plus extra PRI reads and bring-up notes of SEC2 `+0x3c0`, `+0x3c4` and CPUCTL, with no register write added or changed. Order: base x2 back to back, #6 x3, base, then the local #6 + #7 + #5 stack x2, then production.

| build | head | host gate | kernel unit | bench (both cards) |
|---|---|---|---|---|
| base | `fd1cabd4` | | | 3/3 clean (two back to back, one after #6) |
| #6 her2604d, SEC2 reset/unload | `1681a46c` | 9/9, 2805 cargo | 263 | **3/3 clean**: ACR accepted, CUDA + peer copy byte-exact, ACR unload `0x1d`, unload 10.6 s, no reboot |
| #6 + #7 + #5 stack (local merge, one duplicate `le` import dropped, never pushed) | `79be9105` | 9/9, 2814 | 263 | 2/2 clean (GP102 never reaches #5/#7's code) |
| #5 her2604d, GP106 clock path | `fca5f343` | 9/9, 2810 | 255 | not reached on GP102 |
| #7 her2604d, PROM fallback | `a3ec1386` | 9/9, 2809 | 255 | not reached on GP102 |
| #9 forkymcforkface, P4 cold POST | `428eb187` | 9/9, 2805 | 255 | doc-only change since the 12-16 bench |

SEC2 words, identical on both cards in every cycle (`+0x3c0` / `+0x3c4` / CPUCTL):
- before the load reset, base and #6 alike: `0 / 0x67 / 0x10`. #6 sends no halt (CPUCTL bit 4 set), sees RESET_ALLOWED clear and writes no RESET; bind and stage succeed.
- teardown, SEC2 running: CPUCTL `0x60`; #6 sends the halt, `+0x3c4` still reads `0x67` right after it, and RESET is skipped.
- after the teardown: `0 / 0x67 / 0x10`.
- the base writes RESET 1 then 0 at `0x67`, but `+0x3c0` reads back 0 right after the 1, so its reset isn't taken in this state either.

Failures included, on purpose:
- **Our 12-16 reading was wrong.** We said a healthy card reads `+0x3c4 0x77` after a normal unload and that #6's sequence cleared bit 4. In fact `0x67` is what every nvidia_rs unload leaves here (base, production and #6 alike), as greg-a-atkinson also found on a Tesla P40. Our one `0x77` read came after the first production session following a reboot. The three words we read in the wedged state on 12-16 match today's healthy ones, so they never showed the damage.
- The only load-path change from `ba70e37c` (failed, wedged until reboot) to `1681a46c` (clean) is a guard that skips the Falcon halt command when SEC2 already reports halted. That points at the halt sent to an already-halted SEC2, not at RESET_ALLOWED.
- Not covered: the first load after a cold boot (SEC2 `0x77`), and a load after a stock driver unload.

Qwen4 was down 04:30:26 to 04:36:55 PT. Logs, notes patches, gate output and the merge resolution: `fork-6-retest-20261217/`. Raw journals keep only the named SEC2 words from the extra notes.
