# Strata v0.2.44 on two GTX 1080 Tis at PCIe Gen3, 2026-12-26: nine PR tests, the #11003 rerun, new baselines, and a correction to our morning numbers

**Question:** which open Strata PRs help on Pascal, and what do these cards really do now that the PCIe link runs at full speed?

**Short answer**
- **Two PRs clearly help on two cards.** #11757 makes long Glimmer prompts about 67% faster, and #11743 makes Glimmer replies up to 32% faster when few drafted tokens are accepted. The text was identical in both.
- **NemoChonk long prompts on Pascal are about 65% faster with one existing setting**, `NCX_PP_CHUNK=4096`. #10672 adds 23%, and #11636 adds up to 28% on top of the 8192 setting.
- **Qwen4 still answers at about 72 tok/s on one card** when it has the machine to itself, and at about 60 with a second model loaded.
- **Our Gen1 results from the same morning overstated some of these gains by a lot.** The link was stuck at 2.5 GT/s. The same 4096 setting looked like 4.3x there.

## Setup
- Two GTX 1080 Ti 11 GB (sm_61), i7-9700K (8 cores, AVX2), 64 GB RAM.
- Kernel driver: `nvidia_rs` (nvdriver, open Rust driver) with 580.178.04 userspace, CUDA 12.9. This is not NVIDIA's own kernel module.
- PCIe 8.0 GT/s x8 on both cards, recorded in every run.
- Strata main is `464a7bde8` (v0.2.44). Each PR was built from its head. #11636, #11605, #11351 and #11172 were first merged onto that main. Exact commits: `build/`.
- #10672 and #10657 are on older bases and were compared with those bases.
- Greedy decoding. Order was A, B, B, A unless noted. Each cell with two numbers is the two runs.
- Two-card and Ultra tests ran with nothing else on the bench. The one-card tests marked † ran while a production Qwen4 stayed up on the other card.

## Two cards
**#11757, faster Glimmer prompts in server mode** (Q4_K_M), prompt tok/s:

| Prompt | main | PR | Change |
|---|--:|--:|--:|
| 8K | 200.8, 201.5 | 334.6, 334.3 | +66% |
| 16K | 178.4, 178.0 | 298.2, 298.7 | +67% |

Reply speed did not change. Text identical in all four runs.

**#11743, `--adaptive-verify`** (Glimmer Q4_K_M with the DFlash drafter), reply tok/s:

| Prompt | off | on | Change |
|---|--:|--:|--:|
| d0 (few drafts accepted) | 10.80, 10.69 | 14.14, 14.20 | +32% |
| copy | 21.42, 21.49 | 24.35, 23.98 | +13% |
| c1 | 27.25, 26.63 | 29.49, 28.94 | +8% |
| c2 | 30.60, 30.24 | 29.95, 29.86 | −2% |

Text identical in all four runs.

**#11172, `NCX_PEER_SUM`** (NemoChonk Compact), prompt tok/s:

| Prompt | off | on |
|---|--:|--:|
| 4.8K | 271.2, 291.5 | 276.2, 295.7 |
| 16K | 273.7, 275.7 | 278.7, 284.0 |
| 32K | 269.8, 269.6 | 274.8, 274.1 |

About 2%. Runs of the same setting differed by up to 7%, so this is weak evidence. With it on, two of the five answers were worded differently, the same way in both runs.

**#11351, `NCX_PEER_POOL_DIRECT`** (NemoChonk Compact): no gain seen. Replies 30.83, 27.98 tok/s off and 30.40, 30.38 on; 4.8K prompt 288, 270 off and 288, 288 on. The two "off" runs differ by 10%, and we found no log line proving that the direct path was in use. Text identical.

## One card
**NemoChonk Compact long prompts** †, prompt tok/s, then the first reply after that prompt:

| Setting | 4.8K prompt | 16K prompt | First reply after 16K |
|---|--:|--:|--:|
| main, default | 210.6, 210.9 | 214.5, 214.1 | 27.1, 26.5 |
| main, `NCX_PP_CHUNK=2048` | 333.1, 327.4 | 341.6, 341.3 | 22.9, 22.8 |
| main, `NCX_PP_CHUNK=4096` | 333.9, 336.1 | 352.8, 353.9 | 21.2, 21.2 |
| main, `NCX_PP_CHUNK=8192` | 300.8, 299.8 | 345.7, 346.1 | 22.8, 22.7 |
| #11636, `NCX_PP_CHUNK=8192` | 380.8, 386.7 | 360.9, 359.0 | 23.0, 23.0 |
| #11636, nothing set (1 run) | 210.4 | 217.7 | 29.1 |

- **4096 gives +65% at 16K and +59% at 4.8K.** Only the first reply after a long prompt is slower. The second and third are back to 30 and 31 tok/s, the same as the default.
- **#11636 at 8192 gives +28% at 4.8K and +4% at 16K** over main at 8192. With nothing set it changes nothing here, because Pascal does not use the larger chunk by default.
- The hidden phrase was recalled in every run. With 4096 the wording before it differed from the default at both lengths, with 2048 at 16K only. #11636 matched the default at both.

**`NCX_PP_DEFER=1` on top of `NCX_PP_CHUNK=4096`** † (main, order off, on, on, off). Pascal leaves this off by default too. Prompt tok/s:

| Prompt | off | on |
|---|--:|--:|
| 4.8K | 334.4, 332.2 | 336.2, 335.4 |
| 16K | 354.4, 321.1 | 354.6, 354.0 |
| first short prompt after a long one | 18.1 to 18.3 | 21.1 to 22.6 |
| second short prompt after a long one | 21.7 to 22.9 | 27.8 to 27.9 |

No gain on long prompts, about 23% on short ones. Text identical in all four runs. The second "off" run was about 9% slower in most rows, replies included, for a reason we did not find.

**#10672, `NCX_CPU_PP`** †, prompt tok/s, against its own base (one run: 203.9 and 202.2):

| Prompt | off | on | Change |
|---|--:|--:|--:|
| 4.8K | 203.3, 203.5 | 248.9, 245.7 | +22% |
| 6.1K | 212.5, 213.3 | 265.0, 260.3 | +23% |
| 16K | 210.6, 211.1 | 261.2, 257.1 | +23% |

Reply speed unchanged, recall correct. Three of the six answers with it on were worded differently.

**#11385, `NCX_W2_COL`** (NemoChonk Ultra): replies +6% (31.18, 31.22 off; 33.12, 33.08 on). The 4.8K prompt was 3% slower (160.9, 161.2 off; 156.2, 156.0 on). 11,464 of 14,336 experts were converted. With it on, four of the six answers were worded differently, the same way in both runs. On the Compact pack we saw no difference this morning.

**#11605, NemoChonk IQ2_XXS GGUF:** replies about 11% faster, prompts unchanged (142, 141 tok/s on main; 142, 138 with the PR). Reply tok/s, 200 tokens each, order main, PR, PR, main †:

| Prompt | main | PR |
|---|--:|--:|
| chat 1 | 48.9, 43.8 | 53.4, 54.0 |
| chat 2 | 43.1, 43.2 | 48.9, 48.4 |
| chat 3 | 47.3, 47.3 | 53.5, 53.3 |
| chat 4 | 50.1, 50.5 | 56.3, 52.5 |
| chat 5 | 49.5, 45.9 | 53.7, 50.2 |
| chat 6 | 51.5, 48.7 | 55.2, 50.1 |
| chat 7 | 43.0, 43.6 | 49.7, 47.4 |
| after a 4.8K prompt | 42.8, 38.6 | 49.1, 46.0 |

The PR was at least as fast in the mean of every row, but runs of the same build differed by up to 12%. The PR's wording differed from main's on all seven chat prompts. Main also differed from itself on four of them. The hidden phrase was recalled in every run.

**#10657, CPU expert code** (its own test program, 7 threads, base/PR/PR/base), all four runs report PASS. Time per batch in ms, lower is better:

| Case | base | PR |
|---|--:|--:|
| int8, one expert | 0.436, 0.461 | 0.120, 0.110 |
| int8, two experts | 0.583, 0.589 | 0.233, 0.215 |
| int8, four experts | 0.695, 0.687 | 0.420, 0.395 |
| int8, ten experts | 1.268, 1.226 | 1.151, 1.145 |
| int8, 80-expert batches (E8P/E8P) | 6.58, 6.57 | 5.82, 5.83 |
| **float AVX2, ten experts** | 1.279, 1.272 | **1.705, 1.702 (slower)** |
| **float AVX1, ten experts** | 1.515, 1.531 | **2.052, 2.048 (slower)** |

This is a kernel test, not reply speed.

**#11003, suffix lookahead on Pascal** † (Glimmer IQ2_XS, nine prompts, 256 tokens, `--profile` on every run), reply tok/s:

| Prompt | `--suffix 0` | default | start narrow |
|---|--:|--:|--:|
| d0 | 14.81, 14.77 | 12.44, 12.46 | 14.36, 14.39 |
| d1 | 14.67, 14.63 | 11.19, 11.22 | 14.51, 14.46 |
| d2 | 14.65, 14.54 | 13.00, 12.97 | 13.99, 13.87 |
| d3 | 14.56, 14.49 | 11.58, 11.70 | 13.77, 13.79 |
| d4 | 14.55, 14.49 | 13.70, 13.71 | 14.51, 14.45 |
| c1 | 14.45, 14.42 | 9.48, 9.47 | 12.98, 12.93 |
| c2 | 14.40, 14.40 | 17.90, 18.12 | 17.90, 17.88 |
| c3 | 14.44, 14.43 | 15.29, 15.14 | 14.74, 14.73 |
| copy | 14.45, 14.40 | 16.17, 16.03 | 17.81, 17.85 |

Time by round width, all nine prompts together, first run of each:

| Arm | Width | Rounds | Tokens committed | ms per round | ms per committed token |
|---|--:|--:|--:|--:|--:|
| `--suffix 0` | 1 | 2295 | 2295 | 68.7 | 68.7 |
| default | 1 | 1602 | 1602 | 69.0 | 69.0 |
| default | 8 | 2 | 2 | 343.1 | 343.1 |
| default | 16 | 89 | 601 | 667.9 | 98.9 |
| start narrow | 1 | 1604 | 1604 | 68.6 | 68.6 |
| start narrow | 4 | 71 | 189 | 185.6 | 69.7 |
| start narrow | 16 | 38 | 400 | 665.8 | 63.2 |

- **Correction, 2026-12-28:** the timer patch counts tokens before the output limit is applied, so "tokens committed" can be slightly too high and "ms per committed token" slightly too low for prompts that hit the limit. Found by @robert-bjorkman on [#11003](https://github.com/Niko1221/Strata/issues/11003). The tok/s figures are not affected.
- Geometric mean over the nine prompts: start narrow is 13% faster than the default and 2% faster than `--suffix 0`. The default is 9% slower than `--suffix 0`.
- `--suffix 0` still wins on all six low-acceptance prompts (by 0 to 10%). Start narrow wins clearly on c2 and `copy`.
- Default and start narrow produced the same text on all nine prompts. `--suffix 0` differed from them on seven, and c2 and c3 ended earlier with lookahead on, so those rows compare different texts.
- Both patches: `build/11003-*.patch`.

## Baselines at Gen3 †
Greedy, one card. Qwen4 and NemoChonk: median of five short answers.

| Model | Reply, Gen1 morning | Reply, Gen3 | 16K prompt, Gen1 | 16K prompt, Gen3 |
|---|--:|--:|--:|--:|
| Qwen4-35B-A3B UD-IQ4_NL, MTP on | 51.3 | 59.0 | 653 | 954 |
| Qwen4-35B-A3B UD-IQ4_NL, MTP off | 47.5 | 55.4 | 740 | 963 |
| Qwen4-35B-A3B GSQ-RCO IQ3_XXS, MTP on | 66.2, 61.1 | 79.7 | 834, 811 | 938 |
| Muse-Glimmer 1.5 30B IQ2_XS | 12.6 | 12.6 | 82 | 81 |
| NemoChonk Compact, defaults | 25.5 | 30.9 | 72 | 211 |
| NemoChonk Compact, `NCX_TRUNK_DP=1 NCX_EXP_I8=2` | 29.5 | 39.6 | 72 | 211 |

## Qwen4: 72 tok/s on 12-21, less today
Qwen4 IQ4_NL, MTP on, order new, old, old, new, new, old †. Each reply figure is the median of five answers:

| Engine | Reply tok/s | 4K prompt | 16K | 32K |
|---|--:|--:|--:|--:|
| 0.1.89 on 12-21 ([receipt](../../gtx1080ti-nvdriver/strata-0237-20261222/)) | 72.0 | 899 | 975 | 959 |
| 0.1.89 tonight, three runs | 60.5, 60.8, 66.4 | 882, 881, 875 | 952, 955, 954 | 936, 934, 936 |
| 0.1.94 tonight, three runs | 57.6, 59.9, 52.9 | 874, 861, 880 | 954, 937, 953 | 936, 921, 936 |

- **The slow link explains the prompts, not the replies.** Prompts are back within about 3% of 12-21. MTP replies are not.
- **Without MTP there is no gap:** 55.4 tonight and 55.4 on 12-21.
- **The engine version explains a little at most.** The older engine was faster in all three runs (medians 60.8 and 57.6), but neither reaches 72.
- Flags, expert slots (2,809) and cache hit rate match 12-21. What differed was that production had been stopped on 12-21, so we stopped it again:

**Production stopped, 16:32 to 16:36,** MTP on, replies only, in this order:

| Run | Engine | Card | Reply tok/s (median of 5) |
|--:|---|---|--:|
| 1 | 0.1.89 | 0 | 69.2 |
| 2 | 0.1.89 | 1 (the 12-21 card) | 74.6 |
| 3 | 0.1.94 | 0 | 71.1 |
| 4 | 0.1.89 | 1 | 73.3 |
| 5 | 0.1.89 | 0 | 69.7 |

- **The 72 holds.** A second model being loaded costs about 15% of the MTP reply speed on this machine, even when it is answering nothing. We did not find out how; without MTP there is no loss.
- Neither the engine version nor the card explains the gap. Card 1 was about 6% faster than card 0.
- **So every † number here is what the card does with a second model loaded.** The comparisons hold, because both sides ran the same way, but the card alone may be faster.

## What went wrong, and limits
- The Gen1 morning numbers for `NCX_PP_CHUNK` and #10672 were held back and are replaced by the ones above.
- The first #11605 test used a bare prompt. The model repeated it over and over, so its 127 to 130 tok/s reply speeds mean nothing. Kept in `runs/11605-first-try/`.
- One machine, one CPU, two runs per setting. Nothing here has been run on NVIDIA's own kernel module or on a P40.

Prepared with a coding agent (Claude).
