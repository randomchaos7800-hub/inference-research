# 2026-12-17: nvdriver #1820 (GP102 live memory clock from the PLL readback) on two GTX 1080 Tis

- **#1820** (her2604d, head `e6ef394b`, base master `297b1eea`) adds GP102 to the memory-clock PLL decode that #1787 added for GP106. Without it, a GP102 reports the architecture seed of 1251 MHz as its memory clock even at idle. The PR's own vectors come from greg-a-atkinson's Tesla P40 reads in nvdriver#1186.
- **Result, physical silicon, both cards, two cycles per build:** at idle, hwmon `mem_clock_mhz` and `nvidia-smi -q -d CLOCK` go from **1251 MHz (base) to 405 MHz (head)**. P8 in both cases.
- 405 matches three things:
  - an offline decode of the nine PLL words, read with no driver bound;
  - our production driver's idle reading on the same cards;
  - the P8 value stock reports on greg's P40 (we did not load NVIDIA's driver today).
- **Not covered:** P0 and the cascaded PLL route. Upstream master can't open CUDA on a 1080 Ti (`RM_CONTROL 0xa06c0101` returns `0x65`, as on 12-16), so there was no load and no P-state change.
- **A reboot was needed, and not because of #1820:**
  - Every unload of a master build, base and head alike, logged `runtime worker teardown failed (-5); GPU session quarantined` on both cards.
  - Our production driver then failed its first open on both cards, and its unbind asked for a reboot.
  - The 12-16 master control did the same at unload; we missed that line then.
  - Qwen4 was down 9 min 16 s.

## Builds

| build | commit | module build-id | load params |
|---|---|---|---|
| base | upstream master `297b1eeaac9d` (the PR's base) | `fd62ecb397c9…` | `runtime_engines=1 pci_target=* driver_version=580.178.04` |
| #1820 | `e6ef394bdc91` | `bf149276292a…` | same |
| production | our GP102 branch (not master) | `3cc7b59e2148…` | production set (`gp10x_mclk_p0=3` etc.) |

**Host gate on both commits** (fmt, clippy `-D warnings`, `cargo test --workspace`, `make modules` for 7.3.6-2 with `check_kernel_module.py` (largest_stack 1016), codegen audits, gate cases, kernel archive, `run-host-fixtures.sh` 66, `test_kernel_unit.sh` 363): all pass.
- Head: 3321 workspace tests pass, including the PR's three `gm107_clock` tests.
- Base: 3319 pass.
- With the `ChipId::Gp102` line removed from the head, the PR's chip-set test fails as it should.

Logs: `logs/gate/`.

## Idle results (both cards, 2x GTX 1080 Ti `10de:1b06`, VBIOS 86.02.39.00.90)

| | card 0 (`01:00.0`) | card 1 (`02:00.0`) |
|---|---|---|
| base `297b1eea`: hwmon `mem_clock_mhz` (34 samples) | 1251 | 1251 |
| base: `nvidia-smi` P-state, memory clock | P8, 1251 MHz | P8, 1251 MHz |
| **#1820 `e6ef394b`: hwmon `mem_clock_mhz` (34 samples)** | **405** | **405** |
| **#1820: `nvidia-smi` P-state, memory clock** | **P8, 405 MHz** | **P8, 405 MHz** |
| PLL words with no driver bound, decoded offline | 405 000 kHz, reference route | 405 000 kHz, reference route |
| production 3cc7b59e idle / under SGEMM | 405 / 5508 MHz | 405 / 5508 MHz |

- Before the first open, hwmon reads ENODATA on base and head alike.
- **PLL words.** They were the same on both cards at all five points, two passes each: after the production unload, and after each of the four master unloads.
  - `0x1373f4=0x00001111 0x137320=0 0x101000=0x00400080 0x132020=0x20030001 0x132024=0x00043b01 0x13202c=0x300 0x132030=0x10000006 0x132000=0x98010002 0x132004=0x00011401`
  - That is greg's P40 P8 vector word for word, except `0x132004` (`0x00010d01` on the P40). The reference route doesn't read that word.
- **How the words were read.** `logs/bench/pllread.py` uses a read-only `mmap` of `resource0`. The kernel refuses that mapping (EINVAL) while nvidia_rs is bound, so the words could not be read during a load. `logs/bench/decode.py` is a Python transcription of the decoder; it reproduces the PR's P40 vectors (405 000 / 3 615 300 kHz).

## What went wrong, in order

1. **Every master unload quarantined the cards.** Base and head alike logged `runtime worker teardown failed (-5); GPU session quarantined` on both cards (notes `49570001 00074000`, `49570002 00002254`, `50540001 1`).
2. **Production then failed to start.** Loading production directly after master gave bring-up note `4c470035 0` on both cards, CUDA saw 0 devices and nvidia-smi found no devices. On 12-16 a #476 build sat between master and production, and production came up.
3. **The retry asked for a reboot.** `rmmod` refused ("in use", no user processes), and the unbind logged `GP107 retirement failed, reboot required before reuse or unload` on both cards.
4. **We saved the logs, then rebooted** (05:05). Production came up at boot and passed its smoke on both cards (peer copy 6.26 GB/s, byte-exact). Qwen4 `/health` was OK at 05:08:27.

Kernel logs: `logs/kernel/`. The chain is in `failure-excerpt.txt`.

## Caveats

- One box, two cards of the same model. Idle only, and only on the reference PLL route.
- Whether the decode is right for GDDR5X at P0 (cascaded route, `0x132004` multiplier 0x14 here vs 0x0d on the P40's GDDR5) is untested.
- NVIDIA's driver was not loaded in this session, so the stock comparison is greg's P40 at P8 (405 MHz), not these cards.

Raw logs: `logs/`, with no firmware and no modules (`SHA256SUMS` records the module hashes). Report and draft comment: kept privately until posted.
