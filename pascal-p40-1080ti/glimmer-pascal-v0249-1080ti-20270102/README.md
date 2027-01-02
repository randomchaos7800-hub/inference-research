# Muse Glimmer 1.5 on a GTX 1080 Ti: our Pascal changes against Strata v0.2.49, 2027-01-02

**Two questions, both promised on GitHub:**
1. Strata v0.2.49 brought Pascal kernels of its own. Do our three changes from [#11046](https://github.com/Niko1221/Strata/issues/11046) still beat it?
2. Is the default lookahead still slower than `--suffix 0` ([#11003](https://github.com/Niko1221/Strata/issues/11003))?

**Short answer**
- **Writing: yes, ours is still faster.** 45% at temperature 0 and 21% at temperature 1.0, over eight prompts.
- **Reading prompts: no, v0.2.49 is far faster.** 258 tok/s against our 89 on a 4,096-token prompt. Our branch sits on an older base without the new reading code. So nobody should use our branch as it is. The writing part is worth moving to v0.2.49.
- **The default lookahead still costs speed on prose at temperature 0:** 13.8 tok/s against 14.9 without it, 7% less. On text that repeats itself it wins clearly. Over all eight prompts it is 4% ahead.
- **At temperature 1.0 it makes no difference,** because the engine offered no lookahead tokens at all.

## Writing, tok/s, both runs shown

**Temperature 0**

| Prompt | v0.2.49, `--suffix 0` | v0.2.49, default | Our branch, default |
|---|--:|--:|--:|
| prose 1 | 14.96, 15.06 | 13.88, 13.86 | 18.16, 18.04 |
| prose 2 | 14.86, 14.96 | 12.86, 12.76 | 18.75, 18.75 |
| prose 3 | 14.86, 14.86 | 13.83, 13.98 | 18.39, 18.40 |
| prose 4 | 14.87, 14.86 | 12.56, 12.52 | 18.55, 18.55 |
| prose 5 | 14.85, 14.86 | 14.32, 14.24 | 18.80, 18.81 |
| list to JSON | 14.83, 14.83 | 14.05, 14.10 | 20.22, 20.23 |
| code edit, then repeat the function | 14.95, 14.83 | 26.24, 25.79 | 38.77, 38.74 |
| repeat a paragraph | 14.84, 14.83 | 20.21, 20.28 | 36.91, 36.92 |
| after a 4,096-token prompt | 14.28, 14.32, 14.24, 14.22 | 13.64, 13.73, 13.83, 13.73 | 18.90, 18.89, 18.93, 18.93 |

**Temperature 1.0**

| | v0.2.49, `--suffix 0` | v0.2.49, default | Our branch, default |
|---|--:|--:|--:|
| eight prompts, lowest to highest | 12.14 to 12.33 | 12.11 to 12.32 | 14.66 to 14.96 |
| after a 4,096-token prompt | 11.89, 11.59 | 11.89, 11.87 | 14.00, 13.98 |

Percentages are geometric means over the eight prompts, without the 4K one. Temperature 1.0 is slower than temperature 0 for every program, also without lookahead. We didn't look into why.

## Reading, tok/s

| | v0.2.49 | Our branch |
|---|--:|--:|
| 4,096 tokens | 258 (257.7 to 258.5) | 89 (89.3 to 89.4) |
| 169 to 174 tokens | 107 to 114 | 81 to 84 |
| 249 to 252 tokens | 152 to 160 | 92 to 94 |

Memory on the card: 9.66 GiB for v0.2.49, 8.34 GiB for our branch.

## Which of our changes helps
This run has all three together, so it can't separate them. At temperature 1.0 no lookahead ran, so that 21% can't come from the wide-verify change. It points to the single-token one.

## Same text?
Every program repeated its own text exactly in its second run. At temperature 0:
- v0.2.49 with the default lookahead gave a different text than with `--suffix 0` on five of the eight prompts, and after the 4K prompt.
- Our branch gave a different text than v0.2.49 on all eight, and the same one after the 4K prompt.

We compared token ids only and did not judge quality.

## Setup
- One GTX 1080 Ti 11 GB (sm_61), no display. Qwen4 and NemoChonk were loaded on two other cards and could be used during the test. Threadripper 1920X, 62 GB RAM.
- nvdriver v3.6.10 (open Rust kernel driver) with NVIDIA's 580.178.04 userspace. Not NVIDIA's own kernel module.
- v0.2.49: the official `strata-glimmer` 0.1.101 CUDA 12 package. Ours: `glimmer-sm61-lossless-verify` at `d8625dbea`, on old base `dcdffb052`, built for sm_61 ([harness/brC.sh](harness/brC.sh)).
- Muse Glimmer 1.5 30B GSQ-RCO IQ2_XS, `--ctx 32768 --parallel 1 --kv auto`, no environment settings, no drafter, 256 tokens an answer.
- Order: `--suffix 0`, default, ours, ours, default, `--suffix 0`, a fresh start each, after a warm-up run that isn't counted. Median clock under load 1,784 to 1,835 MHz, highest temperature 68 C. Once a second in `logs/*/card.csv`.

## Not tested
Our changes moved onto v0.2.49, each change alone, other file sizes, a DFlash drafter, NVIDIA's own kernel driver.
