# Strata PR #12173: faster NemoChonk prompts on Pascal, 2026-12-28

**Question:** the draft PR [#12173](https://github.com/Niko1221/Strata/pull/12173) adds a switch, `NCX_TRUNK_F32=1`, that should make Pascal cards read prompts faster. Does it work on our cards, and does it change the answers?

**Short answer: prompts are about twice as fast on both cards, and reply speed stays the same.** With the switch off, the results are identical to main. With it on, the model's predictions shift slightly.

| NemoChonk 95B IQ2_XXS (GGUF), tok/s | Tesla P40, off | P40, on | GTX 1080 Ti, off | 1080 Ti, on |
|---|--:|--:|--:|--:|
| 4K prompt | 122.5, 122.8 | **249.9, 250.0** | 154.1, 154.1 | **284.0, 282.5** |
| 16K prompt | 122.2 | **248.0** | 152.8 | **277.7** |
| Replies, 128 tokens | 46.5 | 46.4, 46.4 | 51.9 | 52.4, 51.3 |

Each number is one run from a fresh start, one card at a time. Order: off, on, on, off.

**Do not combine it with `NCX_PP_CHUNK=4096`.** On the P40 that setting lowers the speed with the switch on to 186.9 (4K) and 185.5 (16K). With the switch off it changes nothing here (120.0 and 119.9). It did help on the Compact pack in [an earlier test](../strata-0.2.44-gen3-20261226/).

## Does it change the results?
We used the engine's own `golden` mode. It records the 64 most likely next tokens at every position of a text. We compared 10,240 positions against main (`464a7bde8`), with the same model file.

| Compared with main | Average KLD | 99% of positions below | Same top choice |
|---|--:|--:|--:|
| Main, run again (P40) | 0 | 0 | 100% |
| Main with 512-token chunks (both cards) | 0 | 0 | 100% |
| PR, switch off (both cards) | 0 | 0 | 100% |
| **PR, switch on (both cards)** | **0.00134** | 0.0172 | **98.49%** |

- The numbers with the switch on are the same on both cards, down to the last digit.
- The top choice changed at 155 positions. In all of them the two best tokens were close: at most 0.50 apart in log probability.
- **This is not the Golden-36 test that Strata asks for.** That one compares with the full-precision model. Ours only shows how far the switch moves the results from main, not which of the two is more accurate.

**Written answers,** five questions at temperature 0, up to 128 tokens. The number is the first token that differs:

| | bicycle | code | minutes | letter | passphrase in a 3.6K prompt |
|---|--:|--:|--:|--:|--:|
| P40, on against main | 54 | 84 | same | 46 | same |
| 1080 Ti, on against main | 115 | 61 | same | 46 | 2 |
| For scale: main on the 1080 Ti against main on the P40 | 54 | same | same | 68 | 2 |

Main also words three of the five answers differently on the two cards. The time question (155 minutes) and the passphrase were right in every run. With the switch off, all five answers on the P40 match main. We did not run that on the 1080 Ti.

## Setup
- PR commit `550ee73dc`, main `464a7bde8`, both built from source for sm_61 with CUDA 12.9 and g++ 14.
- Pack: NemoChonk Nano 95B GSQ-RCO IQ2_XXS. The PR's author used IQ3_S. Flags: `--ctx 32768 --ram-gib 30.48`.
  - To download it again: `ISTA-DASLab/NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-GGUF`, file `NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-IQ2_XXS.gguf`, 28,141,301,344 bytes, SHA-256 `b989bc6f1353aae89e4678e8c46031fb3d699c4a245674e8d875a4c1f46b7906`. Size and checksum are from Hugging Face on 2026-12-29 (repo unchanged since 2026-12-24). We deleted our copy without saving its own checksum. The same pack was used in [`strata-0.2.44-gen3-20261226`](../strata-0.2.44-gen3-20261226/).
- Tesla P40 24 GB and GTX 1080 Ti 11 GB, nvdriver v3.6.3a test build with 580.178.04 userspace. Threadripper 1920X, 64 GB DDR4-2666.
- Peak 52 C and 210 W on the P40, 72 C and 273 W on the 1080 Ti. No GPU errors (Xid).

## Limits
- One pack, one card at a time. The two-card numbers in the PR were not repeated.
- Another model was loaded on a third card. It answered a few requests, and our script paused the test each time. One 4K run on the P40 with the switch off read 111.0 for that reason. It was left out and repeated (122.8).
- Three "off" runs hit our time limit during the reply part, after the prompt numbers were in. Their reply speeds are missing.
- The P40 test ran in two parts, because a mistake in our script stopped the first. The log of the left-out run and those of three scoring runs were overwritten. Their results are in `results.txt`, where the first part shows a temperature instead of the run's name. The raw scoring files (about 8 MB per run) are not in this folder.
