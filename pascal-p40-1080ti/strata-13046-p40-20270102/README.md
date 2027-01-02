# Strata #13046 on our Tesla P40: not reproduced, 2027-01-02

**Question:** [#13046](https://github.com/Niko1221/Strata/issues/13046) reports NemoChonk 95B with its draft model writing 19 to 25% slower on engine 0.1.100 than on 0.1.96, on a Tesla P40. Do we see it?

**Short answer**
- **No.** All three engines write at 47 to 53 tok/s on our P40, and a step takes about 34 ms on each. The issue has 42 to 56 ms on 0.1.100.
- **`NCX_SPEC_MAXT=2`, which helped there, does little here:** 50 to 51 tok/s against 48 to 53 without it.
- **The setups differ.** They ran the Ultra pack, we ran Compact, which puts a larger share of the model on the card. That may be the reason. We have not tested Ultra.

## Results, tok/s, mean of four prompts, two runs each in mirrored order

| Engine | Temperature 0 | Temperature 1.0 | ms per step, range |
|---|--:|--:|--:|
| 0.1.96 | 49.2, 52.1 | 49.1, 47.2 | 32 to 42 |
| 0.1.101 | 52.8, 48.0 | 48.9, 49.9 | 30 to 39 |
| 0.1.101, `NCX_SPEC_MAXT=2` | 50.4, 50.1 | 50.0, 51.0 | 30 to 32 |

With the reporter's two other settings, `NCX_SPEC_MTPGATE=0 NCX_MTP_HOT_EXPERTS=512`:

| Engine | Temperature 0 | Temperature 1.0 | ms per step, range |
|---|--:|--:|--:|
| 0.1.96 | 51.9, 52.8 | 49.6, 52.4 | 32 to 39 |
| 0.1.100 | 52.9, 50.5 | 48.8, 49.5 | 31 to 37 |
| 0.1.101 | 52.8, 52.4 | 49.9, 49.9 | 33 to 39 |

Two runs of the same engine differ by up to 5 tok/s, so gaps of that size mean nothing here. Per prompt: [sum13046.txt](sum13046.txt).

## Setup
- Tesla P40 at 1531 MHz, Threadripper 1920X, 62 GB RAM. nvdriver v3.6.10 (open kernel driver), NVIDIA 580.178.04 userspace, CUDA 12 packages.
- NemoChonk-Nano-95B-A7B Compact pack with DMTP-5, 131,072 context, about 30.5 GiB RAM limit, 7,602 to 7,620 experts on the card. `NCX_TRUNK_DP=1 NCX_EXP_I8=2 NCX_SPEC_MTP=1 NCX_SPEC_SAMPLED=1`.
- Four prompts of up to 400 tokens, our own texts, temperature 0 first and then 1.0, a fresh start per run. Sampling beyond temperature was left at the server's defaults; the issue used `min_p` 0.005.
- Order: 0.1.96, 0.1.101, MAXT=2, MAXT=2, 0.1.101, 0.1.96, then 0.1.96, 0.1.100, 0.1.101, 0.1.101, 0.1.100, 0.1.96.
- A small Qwen4 server on another card got a short job during three of the twelve runs.
