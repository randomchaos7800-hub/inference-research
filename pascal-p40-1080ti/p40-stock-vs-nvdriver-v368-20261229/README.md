# Tesla P40: nvdriver v3.6.8 against NVIDIA's own driver, same box, same day, 2026-12-29

**Short answer: speed is level. The open driver still uses more power when the card has nothing to do.**

| Tesla P40 24 GB | nvdriver v3.6.8 test build | NVIDIA 580.178.04 |
|---|--:|--:|
| NemoChonk 95B, normal sampling | 37.7 tok/s | 37.4 tok/s |
| Qwen4 35B, six replies | 69.9 to 81.5 tok/s | 70.4 to 81.5 tok/s |
| Qwen4 35B, 16K prompt | 909 tok/s | 924 tok/s |
| Power, 95B loaded and waiting | 51 W | 47 W |
| Power, Qwen4 loaded and waiting | 52 W | 48 W |
| **Power, card empty** | **15.8 W** | **10.7 W** (9.3 to 14.2) |

## Speed
Each number is one run.

| Qwen4 35B | nvdriver, tok/s | NVIDIA, tok/s | Difference | Same text? |
|---|--:|--:|--:|---|
| Code, temperature 0 | 76.8 | 77.5 | -0.9% | yes |
| Math, temperature 0 | 79.4 | 79.8 | -0.5% | yes |
| Tech answer, temperature 0.7 | 70.2 | 70.7 | -0.8% | yes |
| Code, temperature 0.7 | 81.5 | 81.5 | 0.0% | yes |
| Comparison, temperature 0.7 | 75.2 | 75.3 | -0.1% | yes |
| Guide, temperature 0.8 | 69.9 | 70.4 | -0.7% | yes |
| Reading 4K | 917 | 922 | -0.5% | found the passphrase |
| Reading 16K | 909 | 924 | -1.5% | found the passphrase |
| Reading 32K | 880 | 895 | -1.6% | found the passphrase |

- Qwen4 gave exactly the same tokens on both drivers in all six replies. nvdriver was never faster here: 0 to 0.9% behind on replies, 0.5 to 1.6% on prompts.
- **NemoChonk 95B is one 160-token reply per driver**, 37.7 against 37.4. Read it as level, not as a win. The two texts differ. With its draft model on, this engine also gives different texts from one start to the next on the same driver ([receipt](../nemochonk-dmtp5-p40-20261228/)).
- Most power in one reading: 254 W on nvdriver, 261 W on NVIDIA's. The card's limit is 250 W. Readings above it during the prompts: 1 and 7.

## Power when idle
- **Model loaded:** NVIDIA's driver held 51 W for the first 11 seconds after the 95B's reply, then lowered the core from 1531 to 1303 MHz and settled at 46.6 W. nvdriver stayed at 1531 MHz and 51 W for the full minute. Memory was at 3615 MHz on both.
- **Card empty, nvdriver:** 15.8 W in 25 settled readings, before and after the models.
- **Card empty, NVIDIA:** 61 readings in a row, lowest 9.3 W, average 10.7 W, creeping up to 14.2 W by the end. We don't know why it crept up. These come from the void run below, where the P40 sat empty by accident.
- **This updates what we said before.** Until now we quoted 9.2 W for NVIDIA's driver, from a single reading on 2026-12-27. That is the low end. On average the gap is about 5 W, not 6 to 7.

## What went wrong, and what we left out
- **The first 95B run on NVIDIA's driver is void.** It ran on the GTX 1080 Ti by mistake. We ran it again on the P40, after a restart. The table uses the second run (`runs/bench-stock-p40-rerun`). In `runs/bench-stock-p40`, ignore the `nemo95b` speeds.
- **Empty-card readings of about 44 W on NVIDIA's driver are left out.** They appear before and after the models, with the card at full memory speed. In the void run, with the driver kept busy by a model on the other card, the same once-a-second checks read 9 to 14 W. So most likely each check was waking the P40 up when nothing else had the driver open. We did not test that separately.
- **The GTX 1080 Ti comparison is not usable.** The engine measured the PCIe link at 6.6 GB/s on nvdriver and 3.4 on NVIDIA's, and planned its work differently because of it. The raw files are included.

## Limits
- One run per number, nvdriver always first, NVIDIA's second. Differences of about 1% are within what we see between runs.
- Each driver reports its own power. We read nvdriver's through system files and NVIDIA's with `nvidia-smi`, so the two may not compare exactly. We have no wall-socket measurement.

## Setup
- Tesla P40 24 GB, PCIe Gen3 x16, ECC off. Threadripper 1920X, 64 GB DDR4-2666, openSUSE, kernel 7.3.6. Same 580.178.04 userspace on both.
- NemoChonk 95B Compact with DMTP-5 drafting, `NCX_TRUNK_DP=1 NCX_EXP_I8=2`, temperature 0.7, top_p 0.9, top_k 40, seed 42. Qwen4 35B A3B with MTP drafting, int8 KV, 131,072 context.
- Script: `harness/bench_rerun_uuid.py`, the version used for the second 95B run. The first runs used an earlier version of it. The card's ID is removed. Summaries, engine logs and one-second readings: `runs/`.
