# PR #476 MCLK scope guard (FBP topology): silicon check on 2x GTX 1080 Ti

Date: 2026-12-16, 07:20:17–07:21:47 PT on cha0tikbench. This ran inside the single control session with the #1580 master control (see `1580-BENCH.md`, "Control: master 77a2df42"). Logs: `~/work/stack-cr-backlog/1580-bench-logs/control/` (`control.log`, `topo-*.out`, `journal-k-topo.txt`).

## Module

| | |
|---|---|
| Source | `/home/dino/work/nvdriver-476topo`, commit `40cc1f174b36bce4ae06de0803a07c190ed143ee` ("gp102: decode the FBP layout from the fuse words in the MCLK scope guard"); used the prebuilt .ko, not rebuilt |
| sha256 | `115c4272ec273838d4919fbdb755f1f931b117acf046828bb4bbae1465343762` (matches the expected value) |
| build-id | `8cf940bd57319ad572ec164b0341cb1804e48571`, srcversion A2FA088AF295DE738D83E0F |
| vermagic | `7.3.6-2-default SMP preempt mod_unload modversions` |

**Params:** used `runtime_engines=1 pci_target=* driver_version=580.178.04 gp10x_mclk_p0=3`. **Dropped as unknown to this module:** `gp10x_fan_pmu`, `gp10x_boost3`, `gp102_cold_post`. The cards were warm-POSTed, so the cold-POST drop is harmless. `gp102_events` defaulted to on.

## Results: no change on the 1080 Ti. The guard accepts both cards.

| check | card 0 (01:00.0) | card 1 (02:00.0) |
|---|---|---|
| Accept note `4c4701d3` | `0000013e` at 07:20:39 | `0000013e` at 07:20:48 |
| Same note on production (07:22:19) | `0000013e` | `0000013e` (identical) |
| Refusal notes `4c4702a3` / `4c4701eb` / `4c4701ec` / `4c4701ed` / `4c4702a1` / `4c4702a2` / `4c4701ef` | none | none |
| mem_clock under load (hwmon) | 5508 MHz at every sample t=5…45 s | 5508 MHz at every sample |
| mem_clock under load on production (12-14 logs) | 5508 MHz | 5508 MHz |
| mem_clock idle +8 s | 405 MHz (back to P8) | 405 MHz |
| smoke matmul (×2) | 7.98e-07 / 9.21e-07 PASS | 7.30e-07 / 7.46e-07 PASS |
| peer access / peer copy 0→1 (×2) | True; 1.58 / 1.58 GB/s, byte-exact PASS | True |
| 45 s load | 370 sgemm 8192³ in 46.1 s = 8.83 TFLOPS | 370 in 46.0 s = 8.85 TFLOPS |

Note `4c4701d3` decodes as `active_subp0 | (fuse_subp0 & 0xff) << 8`. The value `0x13e` means active_subp0 = 0x3e and fuse_subp0 low byte = 0x01, the traced GTX 1080 Ti layout. It's the same value production logs.

Hwmon during the load:
- gpc 1594 MHz and 830 mV flat on both cards. With no `gp10x_boost3`, the cards stay at rated clocks with no Boost 3.0.
- Power and pwm read NA because this build doesn't publish them to hwmon.

Temperature:
- **Card 01 climbed steadily from 64 C to 81 C over 45 s; card 02 went from 55 C to 67 C.** On production, card 01 ended near 77–78 C with the PMU fan curve driving pwm to about 105–107.
- This build has no `gp10x_fan_pmu`, so the fans weren't under driver control.
- I added an 84 C guard that would have killed the load. It didn't trip, but card 01 ended within 3 C of it.
- This is a fan-control gap in the branch, not a guard issue. Any longer load on this build should keep a thermal guard.

## Kernel log (journalctl -k, 07:20:17–07:21:47)

- No oops, BUG, Xid, warning, fault, timeout or retire.
- Only grep hits: the informational "UVM bridge PMA window is disabled by default" notice (a false positive on "fault"), and at 07:20:17 `runtime worker teardown reported error during remove (-5)` on both cards. That one was emitted by the **master 77a2df42** module while it was being removed; the #476 module wasn't loaded yet.
- #476's own unload at 07:21:47–07:22:00 was clean: unbind and rmmod rc=0.
- Taint stayed at baseline 12288 throughout, with no D-state threads.

## Final state

- Production `3cc7b59e2148b303a0916675ad0eb4ac8737725b` restored at 07:22:00. Smoke PASS, peer copy 6.27 GB/s.
- `bench-gpu free --resume` at 07:22:20. Qwen4 `/health` ok, `loaded: true`.
- GPU_OWNER is back to "serving qwen4 on strata".
