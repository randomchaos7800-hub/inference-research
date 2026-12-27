# Strata v0.2.44 on one GTX 1080 Ti, 2026-12-26: baselines before the Tesla P40, two PR tests, and a 65-minute soak

> **Update, same evening:** repeated at PCIe Gen3 in [the Gen3 receipt](../strata-0.2.44-gen3-20261226/). Use those numbers. The 51 against 72 gap below had two causes: the slow link, and a second model being loaded on the machine. With the machine to itself, Qwen4 gave 69 to 75 tok/s again.

**Question:** what does this card do today on the current release, so that the Tesla P40 has something fair to be compared with?

**Short answer:** everything ran without a crash, but **the PCIe link was stuck at Gen1 (2.5 GT/s x8) all day**, so treat these as slow-link numbers. Qwen4 answered at 51 tok/s, where the same model and flags gave 72 on 12-21. The engine version is not the reason: the December 21 engine is just as slow today.

## Setup
- One EVGA GTX 1080 Ti 11 GB (sm_61, card 0), i7-9700K, 64 GB RAM. A second 1080 Ti kept serving a production Qwen4 the whole time.
- Kernel driver: `nvidia_rs` (nvdriver, open Rust driver) with 580.178.04 userspace, CUDA 12.9. This is not NVIDIA's own kernel module.
- Engines: Qwen4 0.1.94 (release package), NemoChonk 0.1.96 (release package), Glimmer from our PR #11000 on v0.2.44.
- Link speed was sampled every 2 s and read 2.5 GT/s x8 on both cards, under load too.

## Baselines
Greedy. Qwen4 and NemoChonk: median of five short answers. The 16K column is one cold prompt.

| Model | Reply tok/s | 16K prompt tok/s |
|---|--:|--:|
| Qwen4-35B-A3B UD-IQ4_NL, MTP on | 51.3 | 653 |
| Qwen4-35B-A3B UD-IQ4_NL, MTP off | 47.5 | 740 |
| Qwen4-35B-A3B GSQ-RCO IQ3_XXS, MTP on (rerun, two runs) | 66.2, 61.1 | 834, 811 |
| Muse-Glimmer 1.5 30B IQ2_XS | 12.6 | 82 |
| NemoChonk Nano 95B Compact, defaults | 25.5 | 72 |
| NemoChonk Compact, `NCX_TRUNK_DP=1 NCX_EXP_I8=2` | 29.5 | 72 |

The first IQ3_XXS run gave 37.5 and is **not valid**: production was answering a request on the other card during it. It is kept in `runs/1080ti/baselines/q4-iq3xxs/`.

## Is the newer engine slower? No
Qwen4 IQ4_NL, MTP on, run in the order new, old, old, new:

| Engine | Reply tok/s (median of 5) | 4K prompt | 16K | 32K |
|---|--:|--:|--:|--:|
| 0.1.89 on 12-21 ([receipt](../../gtx1080ti-nvdriver/strata-0237-20261222/)) | 72.0 | 899 | 975 | 959 |
| 0.1.89 today | 48.7, 54.8 | 370, 369 | 666, 663 | 655, 654 |
| 0.1.94 today | 38.6, 56.1 | 366, 371 | 656, 678 | 655, 665 |

The slow link is the likely cause, not a proven one. Two other things also changed since 12-21: production was loaded on the second card today, and the 12-21 run used the other card. The 38.6 run is unexplained. With this much spread, these runs cannot show a small difference between the engines.

## PR tests
**#11385 (AVX2 CPU experts), NemoChonk Compact, off/on/on/off:** no difference. Replies 25.72 / 25.63 / 25.66 / 25.65 tok/s, 4.8K prompt 70.96 / 70.97 / 70.98 / 70.92. 4,187 of 14,336 experts were converted. The Ultra pack, where more experts qualify, has not been run.

**#11758 (Glimmer suffix and DFlash drafting), main/PR/PR/main,** reply tok/s:

| Prompt | main | PR | PR | main | main, suffix only (1 run) | main, DFlash only (1 run) |
|---|--:|--:|--:|--:|--:|--:|
| c1 | 9.96 | 10.20 | 10.20 | 9.93 | 10.85 | 10.27 |
| c2 | 15.99 | 16.75 | 16.63 | 15.98 | 17.91 | 16.59 |
| c3 | 9.45 | 9.76 | 9.77 | 9.49 | 15.41 | 9.75 |
| copy | 14.60 | 14.23 | 14.23 | 14.74 | 20.43 | 14.40 |
| d0 | 3.99 | 3.98 | 3.99 | 3.99 | 12.50 | 4.00 |
| d1 | 4.21 | 4.63 | 4.66 | 4.23 | 12.33 | 4.65 |

The PR is a small gain on four prompts, flat on one and slightly slower on `copy`. On this card, leaving the DFlash drafter out helped far more than the PR did.

## 65-minute soak
Qwen4 IQ4_NL with MTP, back-to-back requests: 677 requests, 159,209 tokens written, no errors, no Xid lines. All 56 hidden phrases in the 4K prompts were recalled. Median reply speed was 55.0 tok/s in the first five minutes and 58.7 in the last. Card 0 peaked at 77 C with a median clock of 1911 MHz. Ten of the 621 short replies fell under 35 tok/s; nine of those came in two groups, in the two periods when production was busiest. Table: `runs/1080ti/soak/summary.md`.

## What went wrong
- PCIe stuck at Gen1, as above.
- The first smoke test was stopped by our own memory guard, because builds were still running.
- Card 0 sat idle from 10:13 to 11:16 because one of our wait scripts blocked the queue.
- The soak was skipped the first time because our queue script returned a failure code after a clean finish.

## Not run or not included
- Tests of #10672 and #11636 were run today. Their results may depend on link speed, so they are held until they are repeated at Gen3.
- Two-card tests, CPU-only tests (#10657, #11605) and everything on the P40.

Prepared with a coding agent (Claude).
