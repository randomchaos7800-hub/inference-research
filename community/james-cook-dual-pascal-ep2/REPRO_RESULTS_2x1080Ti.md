# Your Dual-GPU Pascal EP2 Stack, Reproduced on 2× GTX 1080 Ti

**Summary:** We rebuilt your stack from `PUBLIC_REPRO_GUIDE.md` (Strata `v0.2.31` + your PR list + your two C++ patches, `STRATA_EP2=1`, calibrated `STRP` profile, your golden env/flags and `t10_p15` sampling) on a pair of **GTX 1080 Ti 11 GB**. It works as written. Qwen4-35B-A3B decode came in at **87–111 tok/s at `262K` context**, and a **`689K`-token fill recalled 5/5 planted facts**. With P2P available on our board, P2P beat the host mailbox on the same flags. Thank you for writing it all down so carefully.

---

## 1. Hardware & Software (vs. your rig)

| | Your guide | Our test |
| --- | --- | --- |
| GPUs | 2× GTX 1070 8 GB, one on PCIe Gen2 ×4, no P2P | 2× GTX 1080 Ti 11 GB, PCIe 3.0 ×8/×8, P2P available |
| Host | 4th-gen Intel, 32 GB DDR3 | i7-9700K, 62 GB DDR4, no swap device |
| Driver | Stock NVIDIA `580.196.11` | Open-source `nvidia_rs` (nvdriver) kernel module, userspace `580.178.04` |
| CUDA / compiler | CUDA `12.8`, gcc-13 | CUDA `12.9.86`, g++-14.4 (our default g++ 16 is rejected by nvcc) |

**Not retuned for our box:** `--pool-workers 6`, `STRATA_EP2_GDN_K0=10`, and your 8 GB VRAM reserves (`--vram-reserve-mib 192`, `RESERVE0=256`, `RESERVE1=192`). These are your values for a 4C/8T CPU and an asymmetric link, so there is probably more speed left on 11 GB cards.

---

## 2. Results (decode tok/s, your `t10_p15` sampling, thinking off, 300-token jobs)

| Model / Quant | Context | KV | Transport | Cold | Warm | Warm 2 | Prefill |
| --- | --- | --- | --- | ---: | ---: | ---: | --- |
| `UD-IQ4_NL` | `262K` | `int8` | host mailbox | **87.6** | **87.3** | **106.7** | 701 tok/s at 4,457 tokens |
| `UD-IQ4_NL` | `262K` | `int8` | **P2P** | **102.9** | **99.5** | **111.1** | 699 tok/s at 4,457 tokens |
| `GSQ-RCO-IQ3_XXS` | `262K` | `q4_0` | host mailbox | **88.8** | **87.0** | **97.1** | 794 tok/s at 4,457 tokens |
| `UD-IQ4_XS` | `262K` | `int8` | host mailbox | **88.7** | **84.6** | **97.4** | 741 tok/s at 4,457 tokens |
| `UD-IQ4_XS` | `1M` | `q4_0` | host mailbox | | | | **411.5 tok/s prefill over a 689,025-token fill, then 59.5 tok/s on a short answer** |

- **1M recall:** our own 5-fact probe (not your needle), planted across the 689K fill: **5/5**. Wall time 1,675 s. RAM stayed comfortable (about 36 GiB available of 62.6).
- **Experts resident:** `GSQ-IQ3_XXS` kept all experts on the cards (10240/10240, no CPU misses); `UD-IQ4_XS` 262K held 9813/10240; the 1M `q4_0` case held 8514/10240 because the bigger KV left less cache.
- **Temps:** max 69 °C / 62 °C. No Xid, no errors, no thermal pauses.

**For scale, your 1070 numbers from the guide:** `UD-IQ4_XS` 262K int8 cold 55.3–56.0, warm 71.0–73.4; `GSQ` 262K cold 71.4, warm 72.8; 1M deep fill 5/5 at 696.4K.

**One caution on comparing prefill:** your ~506 tok/s headline prefill has no token count in the table, and our 4,457-token number is a different measurement, so I wouldn't read the two prefill columns side by side.

---

## 3. Gotcha We Hit (Worth Adding to Your Pitfalls)

- **`--layer-split auto` vs `STRATA_EP2=1`:** our first window failed on every case with engine exit 2. Our serve config listed both GPUs, so the server appended `--layer-split auto`, and the EP2 binary refuses that flag next to `STRATA_EP2=1`. Fix: list one GPU in the serve config (`gpu: [0]`) and set `CUDA_VISIBLE_DEVICES=0,1` in the env. Also give the config a log path, or the engine's stderr is discarded and you can't see why it exited.

---

## 4. What This Suggests for Your Rig

- **P2P gave +14% to +17% decode** on our board (cold 102.9 vs 87.6, warm 99.5 vs 87.3, same flags). That lines up with your guess that working nvdriver could give you a real boost on the 1070s. Your Gen2 ×4 slot would still cap it.
- **Your two patches held up:** every case ran at `temperature 1.0` with `--mtp` on two cards, and the 1M recall came back 5/5. With your OK we're adding your logit-gather fix to our upstream Strata EP2 PR (#9420), credited to you.

---

## 5. Not Run

A 600-second average, your exact recall needle, a 300-token decode after the 689K fill, the 512K presets, and `UD-Q4_K_XL`. No flag was retuned after the first successful pass.
