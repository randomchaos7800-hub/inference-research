# Tesla P40 at full clocks on other models, next to a GTX 1080 Ti, 2026-12-27

**Question:** with its clocks fixed on nvdriver v3.4, how does the P40 compare with a GTX 1080 Ti in the same machine?

**Short answer: about level or slower on models a 1080 Ti can already run.** The P40 has more memory (24 GB against 11), but lower clocks. We have not yet tested a model that needs its extra room.

| Model | Tesla P40, tok/s | GTX 1080 Ti, tok/s |
|---|--:|--:|
| Qwen4 35B GSQ-RCO-IQ3_XXS, MTP on | 71.9 | 61.0, 70.7, 77.5 |
| Qwen4 35B UD-IQ4_NL, MTP on | 70.2 | 70.6 |
| Qwen4 35B UD-IQ4_NL, MTP off | 53.3 | 59.1 |
| Muse-Glimmer 1.5 30B IQ2_XS | 12.5 | 12.7 |
| NemoChonk 95B Compact, defaults | 25.3 | 32.7 |
| NemoChonk 95B Compact, `NCX_TRUNK_DP=1 NCX_EXP_I8=2` | 38.9 | 46.6 |

| 16K prompt | Tesla P40, tok/s | GTX 1080 Ti, tok/s |
|---|--:|--:|
| Qwen4 GSQ-RCO-IQ3_XXS | 897 | 954 to 964 |
| Qwen4 UD-IQ4_NL, MTP on / off | 922 / 925 | 977 / 982 |
| Muse-Glimmer IQ2_XS | 109 | 82 |
| NemoChonk Compact, defaults / tuned | 294 / 295 | 272 / 298 |

## Reading it
- Replies are medians of five. The 1080 Ti numbers are from [the same evening](../threadripper-2666-numa-20261227/), same machine, engine builds and flags.
- **NemoChonk is slower on the P40 even though it reads almost everything from its own memory:** 99% of expert lookups were in VRAM, against 73% on the 1080 Ti. So the card itself is the limit here. The P40 ran at up to 1531 MHz core and 3615 MHz memory, the 1080 Ti at about 1720 to 1890 and 5508.

## Setup
- P40: PCIe Gen3 x16, die 0, blower at 60%, nvdriver v3.4 test build. 1080 Ti: Gen3 x16, die 1, nvdriver v3.3.5 test build. Threadripper 1920X, 64 GB DDR4-2666, NUMA on, 580.178.04 userspace.
- The production model was loaded and idle on another card. The one exception: it answered a request for about 5 seconds during the IQ3_XXS replies, and our script paused the test for that time.
- The UD-IQ4_NL MTP run on the P40 is from [the driver comparison](../p40-nvdriver-vs-stock-20261227/), with production stopped.
- P40 under load: 190 W average, 284 W peak, 70 C peak. Memory stayed at 3615 MHz in all 356 loaded samples. The core dipped as low as 1303 MHz.

## Limits
- One run per model on the P40. Differences of a few percent are within noise.
- The two cards sit on different CPU dies and used slightly different driver builds.
- Every hidden passphrase was found. No GPU errors (Xid). GPU IDs were removed.
