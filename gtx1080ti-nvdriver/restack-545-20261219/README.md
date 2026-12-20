# Restack 2026-12-19: hardware run receipt (cha0tikbench, 2x GTX 1080 Ti)

- Box: cha0tikbench, kernel 7.3.6-2-default, 580.178.04 userspace, CUDA 12.9 / torch 2.6.0+cu126.
- Cards: 0000:01:00.0 and 0000:02:00.0, both GP102 GeForce GTX 1080 Ti `10de:1b06` (audio `10de:10ef`).
- OLD = pre-restack #1655 head `49a62e90`, module sha256 6412a0e7…0cec.
- NEW = restacked top at revision 8 (tree of `9d72b2094`), module sha256 3141dd50…ae7e. After this run, one telemetry-only correction went into the #530 layer: the published-power window on the 1080 Ti went back to #530's 5 W..350 W. The loads here read 242–248 W, which is inside both windows.
- Production (restored at the end): srcversion 56C69D1AD6A2808576C1C60.
- Parameters, both modules: runtime_engines=1 pci_target=* driver_version=580.178.04 gp10x_fan_pmu=1 gp10x_mclk_p0=3 gp10x_boost3=1. Production's `gp102_cold_post=1` is not a parameter of the stack modules, which ignore it; the stack's own GP102 cold-POST path is built in, without a parameter.
- Ambient: the bench is in the shed at about 34°F, so temperatures read lower than in earlier PR runs. That is an environment difference, not a behaviour change.

## How it was run

There was one module per boot: production first open, then the battery under test, then unload, then reboot. On freshly rebooted cards neither stack module (old head or restack) presented any device: no devices and no cold-POST notes. The stack's GP102 cold-POST path exists (records B-095..B-100), but it was not exercised here and the cause was not investigated, so production opened the cards first. Both stack modules ran through the stack tree's namespace launcher; production's launcher differs and showed no devices with them.

Scripts are in restack2/tools/rs2-hw.sh and hw/killstress.sh. Logs are in hw/bench/seg-OLD and hw/bench/seg-NEW, which hold run log, thermal CSV, full dmesg and wedge state.

## Results (OLD vs NEW)

| Test | OLD 49a62e90 | NEW restack |
|---|---|---|
| nvidia-smi, both cards | OK | OK |
| CUDA smoke both cards + P2P 256 MiB x5 | PASS, 1.58 GB/s byte-exact | PASS, 1.58 GB/s byte-exact |
| ctxtime x6 (total) | 63-67 ms (one 146) | 50-55 ms (one 134); the difference was not investigated |
| cuDNN | 1 FAIL fp16 conv (4.42e-02, pre-existing on production too); rest PASS | identical |
| managed (prtests 192 MiB x200) | PASS, 0 failing checks | PASS, 0 failing checks |
| gdev_managed | PASS | PASS |
| uvm_prefetch_advise_test --mode full | stops at cuModuleLoadData 218: the tool's PTX is `.target sm_70`, so it cannot run on Pascal | identical |
| UVM revoke probe (new: preferred=CPU on GPU-resident pages, CPU touch, GPU write, prefetch both ways; 64 MiB x8) | PASS, 0 mismatches | PASS, 0 mismatches |
| Load: GPC / MCLK | 1683 / 1784 MHz, 5508 MHz | 1683 / 1797 MHz, 5508 MHz |
| NVENC H.264 card0, card1, card0 x2, both | 4/4 PASS, engine list count=10 | 4/4 PASS, engine list count=10 |
| Kill stress x10 (3 procs, SIGKILL, fresh context) | 0 D-state, 0 failures | 0 D-state, 0 failures |
| Kernel log during battery | no Xid / oops / WARN / NVRM | no Xid / oops / WARN / NVRM |
| rmmod after battery | FAILED: teardown clock check 4c4701b7=0x40 → -5, "reboot required", both cards | FAILED: same notes, both cards |

### The unload failure

The unload failure is not caused by the restack: OLD fails identically, with the same note and status, on both cards. It was observed in the shed; there was no warm-room control run, so the temperature link is a guess. A production unload after only `nvidia-smi` passes the check (4c4701b7 = 0). In the first attempt, production also failed teardown (-5) after serving Strata.

The failing check is `verify_clock_state`, which compares a clock or voltage word after the boosted workload. Its GP102 path is identical in OLD and NEW; E-188 changed only GP107, which compares every bit again. It needs a follow-up and is not part of this restack. Each failure needed a reboot; reboots 1–5 are logged in the daily log.

## Thermal (fan off only at the start; then bench-fan-auto.timer: on at 70°C, off after cooling)

PNG: thermal.png. CSVs: thermal-OLD-segment.csv and thermal-NEW-segment.csv, sampled every 2 s, with columns per card plus fan, phase and hwmon_paused. "No data" reads are logged as empty. hwmon reads only once a runtime is up, and it is paused while a module unloads or loads.

**OLD segment (cold start)**
- Fan: turned off after take. The cold idle baseline ran from 15:51:12 to 15:53:10.
- Start temperatures: card0 34.0°C, card1 37.0°C.
- Peak: card0 69.0°C at 15:58:59, 7.9 min after the first reading, during the boost/MCLK load. Card1 peaked at 58.0°C, 8.0 min after the first reading.
- The controller never turned the fan on, because the peak stayed below its 70°C threshold.

**NEW segment (after reboot 4)**
- Fan: `take` switched it on at 16:02:21 and it stayed on, because this segment did not switch it off. The two segments are therefore not a like-for-like thermal comparison. #483's fan curve and thermal safety net never had to act, since both peaks stayed under 70 °C.
- Start temperatures: card0 42°C, card1 40°C.
- Peak: card0 68.0°C and card1 52.0°C, at 16:08:37 and 16:08:39 during the load phase, 6.0–6.1 min after the first reading.

## After the run

- Production module loaded at boot (56C69D1A…).
- `bench-gpu free --resume`: Strata reported `loaded: true`.
- A real completion on port 8040 answered ("ready").
- bench-fan-auto.timer is active.

## Not covered by this run
- GP107 hardware: nothing in Layer A's GP107 code, Layer C's PMU boot or the Quadro P400 path. hardi-ux's P620 runs were on the pre-restack trees.
- The GP102 cold-POST path.
- An explicit UVM revoke (UVM_DISCARD with unmap, or a CPU-preferred non-migratable range group). The revoke probe exercises preferred=CPU and prefetch only. `uvm_prefetch_advise_test` cannot load its sm_70 PTX on Pascal.
- A clean post-workload `rmmod`.
- hwmon pwm1, power and voltage values compared OLD vs NEW beyond the load samples above.

## Note on the "reboot required" wedges (WEDGE-154852, -160050, -161014)
- None of the three happened during kill stress. Kill stress ×10 was clean on both OLD and NEW: no D-state, and a fresh context worked every round.
- Each wedge came at the `rmmod` after the battery:
  - The teardown `verify_clock_state` check returned INVALID_STATE (note `4c4701b7` = 0x40, then `4c4701bf` = -5).
  - The driver then logged "GP107 retirement failed, reboot required".
- WEDGE-154852 was the OLD (pre-restack) module after a short CUDA smoke. WEDGE-160050 was OLD after its full battery. WEDGE-161014 was NEW after its full battery.
- OLD and NEW show the same failure, so this is parity: a pre-existing teardown issue, not a restack regression.
- Possibly related, not folded into the restack: nvdriver#2049 (AILIFE4798, steps 1–2 of #2037). GP10x channels in fault-capable VA spaces set the fault-replay bits, but nvdriver never enables the GP10x replayable fault buffer (`NV_PFIFO 0x2a70..`), so a bad access stalls the SM silently. Our signature is a clock/voltage word mismatch at teardown, not an observed SM stall, so the link is unconfirmed.

## Pushed PR Stack & CI (2026-12-19)

All five PR branches were pushed (`--force-with-lease`) to `randomchaos7800-hub/nvdriver` on top of `master` `16895dc2c` after independent `SAFE` verdicts across Gemini, Qwen, and Grok:

| PR | Branch | Pushed Head | GitHub CI (`build-gate`, `dco`, `cargo`, `nvidia_rs.ko`, `offline python`) |
|---|---|---|---|
| `#545` | `gp102-on-332` | `f7726bf67` | PASS (`MERGEABLE`) |
| `#476` | `gp102-mclk` | `315b9c01a` | PASS (`MERGEABLE`) |
| `#483` | `gp102-fan` | `cceb631de` | PASS (`MERGEABLE`) |
| `#530` | `gp102-boost3` | `94931164d` | PASS (`MERGEABLE`) |
| `#1655` | `gp102-nvenc` | `af1cdd078` | PASS (`MERGEABLE`) |

(The `security-scan` dependency-review check fails repo-wide with `403 Forbidden` due to GitHub Dependency Graph settings, `#1956`.)
