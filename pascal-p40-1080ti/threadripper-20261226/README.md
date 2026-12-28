# Threadripper 1920X with GTX 1080 Tis, first night, 2026-12-26: a 95B model on one card, and two Qwen4 servers in one box

**Question:** the same GTX 1080 Tis moved from an i7-9700K to a Threadripper 1920X. What does the new machine give?

**Short answer**
- **NemoChonk 95B Ultra on one GTX 1080 Ti: 47.4 tok/s**, and a 4.8K prompt read at 467 tok/s, with four existing Strata settings turned on.
- **Most of the reply speed is settings, not the machine.** With the same flags as on the 9700K, replies went from 31.2 to 32.6 tok/s (+5%). The 4.8K prompt went from 161 to 278 tok/s (+72%).
- **Two Qwen4 servers, one per card: about 110 to 135 tok/s combined** over four runs with six CPU cores each. One card alone gives about 73.
- **At default settings the same two servers fall to 10.5 tok/s combined.** Both pin their CPU workers to the same cores.
- One Qwen4 stream split over both cards: 81 to 86 tok/s. The new machine did not help there.

## Setup
- Threadripper 1920X (12 cores, 24 threads, two dies), ASUS ROG Strix X399-E, 4x 16 GB DDR4 on four channels. **The RAM ran at 2133 MT/s**, and the BIOS showed the two dies as one memory pool (no NUMA).
- Two GTX 1080 Ti 11 GB (sm_61). "0a" is at PCIe Gen3 x8 on die 0, "41" at Gen3 x16 on die 1. A Tesla P40 was in the machine without power and was not used.
- Kernel driver: `nvidia_rs` (nvdriver, open Rust driver) with 580.178.04 userspace, CUDA 12.9. This is not NVIDIA's own kernel module.
- NemoChonk: PR #11385's build, the same binary as the [9700K runs](../strata-0.2.44-gen3-20261226/). Qwen4: release engines 0.1.94 ("new") and 0.1.89 ("old"), UD-IQ4_NL, MTP on, int8 KV, greedy.
- Memory bandwidth, own STREAM-style test (`harness/stream.c`, 12 threads, best of 10): copy 34.6, triad 36.5, read 48.0 GB/s. We have no such number for the 9700K, so this does not prove the RAM is the reason for anything.
- Nothing else ran on the GPUs unless stated.

## NemoChonk 95B Ultra on one card (41, x16)
Order: plain, tuned, tuned, plain. Each run: five replies of 128 tokens, then one 4,802-token prompt with a hidden passphrase.

| Machine and settings | Replies, median tok/s | 4.8K prompt tok/s | Reply after it |
|---|--:|--:|--:|
| 9700K, x8, plain | 31.2, 31.2 | 160.9, 161.2 | 27.0, 26.8 |
| Threadripper, x16, plain | 32.6, 32.7 | 280.6, 274.7 | 31.4, 29.5 |
| Threadripper, x16, tuned | **47.4, 47.3** | **467.9, 466.5** | 41.7, 41.6 |

- Plain: `NCX_W2_COL=0`. Tuned: `NCX_W2_COL=1 NCX_TRUNK_DP=1 NCX_EXP_I8=2 NCX_PP_CHUNK=4096`. Both: `--ctx 131072 --ram-gib 42.17 --prefix-cache 0`.
- **We never ran the tuned set on the 9700K with this pack**, so do not read 31 to 47 as the gain from the new machine.
- `NCX_W2_COL` only exists in PR #11385. The other three are in main.
- Strata picked 12 CPU threads here and 4 on the 9700K by itself. The PCIe link is also twice as wide. We did not separate the two in a test. From the source (added 12-27, main `464a7bde8`): NemoChonk uses the CPU for experts only in steps of 8 tokens or fewer, so while writing replies. Prompts are read on the card, and experts that are not in its memory are copied over PCIe. The wider link is therefore the likelier reason for the faster prompts.
- The passphrase was found in every run. Repeats of one setting gave identical text. Tuned and plain replies are worded differently.

## Qwen4 on one card, machine to itself
Median of five 256-token replies: new engine 72.6 and 73.9, old engine 75.8 tok/s (card 41). On the 9700K: new 71.1; old 69.2 and 69.7 on one card, 74.6 and 73.3 on the other. About the same.

With a second Qwen4 loaded but idle on the other card: replies 69.7; prompts 930 (4K), 974 (16K) and 947 (32K) tok/s.

## Qwen4, one stream over both cards
`--layer-split auto`, decode tok/s, one run each. The 9700K gave 82.3 on 12-21 with the old engine.

| Pack | Engine | First card | tok/s |
|---|---|---|--:|
| UD-IQ4_NL | old | 0a (x8) | 80.9 |
| UD-IQ4_NL | new | 0a (x8) | 81.5 |
| UD-IQ4_NL | new | 41 (x16) | 85.0 |
| GSQ-RCO-IQ3_XXS | new | 0a (x8) | 85.9 |

93% of the IQ3_XXS experts were in VRAM, not all.

## The other one-card baselines (23:00, production Qwen4 loaded on 0a)
Same scripts, engines and settings as the [9700K baselines](../strata-0.2.44-gen3-20261226/), which also had production loaded. One run each, median of five replies.

| Model | Reply, 9700K | Reply, Threadripper | 16K prompt, 9700K | 16K prompt, Threadripper |
|---|--:|--:|--:|--:|
| Qwen4 UD-IQ4_NL, MTP on | 59.0 | 69.7 | 954 | 974 |
| Qwen4 UD-IQ4_NL, MTP off | 55.4 | 57.8 | 963 | 981 |
| Qwen4 GSQ-RCO-IQ3_XXS, MTP on | 79.7 | 76.3 | 938 | 954 |
| Muse-Glimmer 1.5 30B IQ2_XS | 12.6 | 12.6 | 81 | 80 |
| NemoChonk Compact, defaults | 30.9 | 31.9 | 211 | 295 |
| NemoChonk Compact, `NCX_TRUNK_DP=1 NCX_EXP_I8=2` | 39.6 | **46.6** | 211 | 297 |

- NemoChonk, which leans on the CPU and system RAM, gained: prompts about 40% faster, and tuned replies 18% faster. Glimmer fits in the card and did not change.
- Our engine paused for 5 seconds during the Glimmer 16K prompt because production got a request. That prompt took about 3.5 minutes, so 80 is at most about 3% low.

## Two Qwen4 servers at once, one per card
New engine on both, the same prompts sent to both at the same time, one request at a time per card, 25 to 30 seconds. "Delivered" also counts prompt reading and the gaps between requests.

| CPU setup | 0a | 41 | Combined | Delivered |
|---|--:|--:|--:|--:|
| Default | 5.3 | 5.3 | **10.5** | 10.3 |
| 5 workers each on their own cores | 65.2 | 63.6 | **128.8** | 112.1 |
| the same, repeat | 64.4 | 61.4 | 125.8 | 108.2 |
| the same, whole process kept on its die | 67.1 | 67.7 | **134.8** | 116.0 |
| the same, repeat | 53.6 | 55.9 | 109.5 | 98.0 |
| 10 workers each with SMT siblings, kept on die | 62.7 | 63.6 | 126.2 | 108.7 |
| the same, repeat | 60.4 | 64.2 | 124.5 | 108.3 |

- The default row has only one reply per card, because each took about 50 seconds.
- **The three split setups cannot be ranked from this.** One setup gave both the best and the worst split result. In the 109.5 run both cards slowed down together from the third reply. We did not log clocks in these runs and do not know why.
- Flags: `--pool-workers 5 --pool-cores 1,2,3,4,5` for one, `--host-core last --pool-workers 5 --pool-cores 6,7,8,9,10` for the other. "Kept on its die" adds `taskset -c 0-5,12-17` and `taskset -c 6-11,18-23`.
- The cost: with split cores, one busy card next to an idle server gave 46 to 70 tok/s. At default settings it gave 67 to 75.

**Beside the real server.** Our production Qwen4 (an older Strata build) stayed up on 0a with cores 0-5, and a second server ran on 41 with cores 6-11. With both busy: production 64.3 (12 replies, 50.7 to 67.8), the second server 59.2 (14 replies, 54.3 to 64.9). **About 123 tok/s together.** The prompts were not the same on both sides.

**Open question:** in that run card 41 dropped from about 1,920 to 1,594 MHz at 71 C after 50 seconds and stayed there to the end. That may cost some speed. It was the only two-server run where we logged clocks, and the card's power reading was missing for that part.

In the one-card runs the clock also dipped below 1,700 MHz, but only briefly. All 20 readings at 275 W or more were in such a dip, and the card's limit is 250 W, so those dips look like the power limit. Of the readings at 71 C or more, 21% were.

## What went wrong
- **Card 41 did not come up at first** ("No devices were found"). It is the BIOS's boot display card, and the kernel's EFI framebuffer held it. Unbinding that fixed it.
- The first baseline run (`runs/1080ti-tr-void-contended/`) hit the core clash with production: 10 tok/s for ours, and about 6 for a real request. That is how we found it. Void.
- The first baseline set was cut short for the headline runs (`runs/1080ti-tr-partial-1/`, the source of the 69.7 row). The rest ran later (`runs/1080ti-tr-one-card/`).
- The first Ultra start ran out of VRAM because our own Qwen4 engine had not finished closing. No numbers came from it.

## Files
`harness/` has the scripts, `runs/` the raw results. `runs/pin.txt` has the output of the core-list comparison.
