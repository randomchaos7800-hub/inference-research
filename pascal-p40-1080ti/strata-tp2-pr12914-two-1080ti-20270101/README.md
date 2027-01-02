# Strata on two GTX 1080 Tis: PRs #12889 and #12914 (TP=2), with and without P2P, 2027-01-01

**Question:** Strata 0.1.100 can split one Qwen4 over two matched cards so both work on every layer ("TP=2") instead of each card taking half the layers ("layer split"). @ibbobud's [#12889](https://github.com/Niko1221/Strata/pull/12889) makes that correct on Pascal and [#12914](https://github.com/Niko1221/Strata/pull/12914) makes it faster. They measured two TITAN Xp (12 GB). Does it hold on two GTX 1080 Tis (11 GB)?

**Short answer**
- **It works.** 162 requests, no wrong check answer, no crash, no driver fault.
- **If the whole model fits on the cards, TP=2 with the PR's switches writes faster:** code 107 to 111 tok/s against 90 to 100 for layer split, prose 95 to 97 against 75 to 84. One more run was clearly slower (76 and 63), see "Slow patches".
- **Layer split still reads long prompts faster:** about 1,320 against 800 tok/s at 17.7K tokens. At 4.2K they are level, about 790.
- **With our bigger production file TP=2 loses**, on writing and on reading. It doesn't fit, and the engine leaves 3 GB of the first card empty.
- **The PR's newest commit, which its author had not run on a card, works here:** with too little memory for a 1,024-token chunk it steps down to 512 before the server is ready, and every answer after that is right.
- **Direct copies between the cards (P2P) work on this box:** byte-exact, 6.6 to 6.8 GB/s. In one run with P2P the engine was no clearly faster.

## Setup
- Threadripper 1920X, 62 GB RAM, two GTX 1080 Ti 11 GB (sm_61), no display. "0a" sits at PCIe Gen3 x8 on one die, "41" at Gen3 x16 on the other, so traffic between them crosses the CPU's internal link.
- Driver: nvdriver v3.6.10 (open Rust kernel driver) with NVIDIA's 580.178.04 userspace, `iommu=pt`. Not NVIDIA's own kernel module.
- Engine: head of #12914, commit `38225c96a`, which contains #12889. Strata 0.1.100, CUDA 12.9, `q4_lite`, sm_61 only ([harness/build.sh](harness/build.sh)). Binary sha256 `173335b4b6f3f75a...`.
- 131,072 context, int8 KV, MTP drafting (`--spec 2`), one request at a time. Temperature 0, except `code-t1` at 1.0. P2P off unless stated.
- **Two model files.** UD-IQ4_NL (21.6 GB) is our production file. GSQ-RCO IQ3_XXS (15 GB) fits completely. For the second we used the n-gram table and the draft head from our production set, because we no longer had its own. That does not change the comparison between modes, but it is not the file as published.
- Our 95B model stayed loaded on a third card, idle. DeepSeek files were being copied to the disk until about 01:48, so during all UD-IQ4_NL runs except the last layer split one.

"All switches" is `STRATA_TP2_PREFILL_I8=1 STRATA_TP2_PER_LAYER_SPLIT=1 STRATA_TP2_PEER_OVERFLOW=1 STRATA_TP2_PREFILL_CHUNK=1024`.

## Results, tok/s, every run shown

**GSQ-RCO IQ3_XXS, all 10,240 experts on the cards**

| Mode | Writing code | Writing prose | Code, temp 1.0 | Reading 4.2K (2 prompts a run) | Reading 17.7K |
|---|--:|--:|--:|--:|--:|
| Layer split | 90, 100 | 75, 84 | 82, 92 | 812, 791, 779, 787 | 1317, 1324 |
| TP=2, no switches | 73 | 80 | 85 | 397, 394 | 411 |
| **TP=2, all switches** | 111, 107, 76 | 95, 97, 63 | 101, 102, 102 | 774, 811, 795, 794, 736, 771 | 793, 802, 787 |
| TP=2, all switches, P2P on | 74 | 63 | 104 | 789, 809 | 811 |
| TP=2, all switches, chunk 2048 | 111 | 96 | 102 | 818, 839 | 829 |

**UD-IQ4_NL, does not fit**

| Mode | Experts on the cards | Writing code | Writing prose | Reading 4.2K | Reading 17.7K |
|---|--:|--:|--:|--:|--:|
| Layer split | 7,960 | 42 (first run, cold), 87, 86, 76 | 75, 75, 78, 65 | 750 to 792 | 927 (cold), 1344, 1349, 1334 |
| TP=2, no switches | 6,856 | 65, 66 | 74, 83 | 358 to 376 | 379, 368 |
| TP=2, all switches | 6,858 | 66, 65 | 71, 72 | 546 to 556 | 573, 572 |
| TP=2, all switches, `--expert-cache 3200` | 6,812 | 73, 67 | 78, 67 | 263, 424, 430, 456 | 444, 456 |

[harness/table.py](harness/table.py) prints these from the logs. Checks: a multiplication, a word problem, and a key code hidden in each long prompt.

## What might help the PR's author
1. **A lopsided expert cache when the model doesn't fit.** With `--expert-cache auto` the first card got 1,959 experts and the second 4,897 to 4,899, while 3.1 to 3.3 GB stayed free on the first. `STRATA_TP2_PEER_OVERFLOW=1` can't fix it, because the second card is already full. The log prices 2,887 MiB for "draft head and buffers", and the cache line before it says the draft head needs 7 more MiB, so that memory may be counted twice. We did not check the source.

   **Corrected later the same day: it is not counted twice.** The PR's author [found the cause](https://github.com/Niko1221/Strata/pull/12914) in our logs. v0.2.48 sets memory aside on the first card for the prompt chunk given with `--prefill` (we used 4096), by the formula 160 + chunk x 680 / 1024 = 2,880 MiB. TP=2 then reads in chunks of 512 or 1,024 and needs far less. 2,880 plus the 7 MiB for the draft head is the 2,887 in our log, and the formula is in `engine/src/program/generate.cpp` (lines 13878 to 13881 at v0.2.48). It happens with the PR's switches off too, so it is not caused by the PR. The author's workaround is `--prefill 1024` with the switches, or 512 without. **So the UD-IQ4_NL rows for TP=2 above ran with fewer experts on the first card than it had room for. We have not rerun them yet.** Rerun on 01-02 with the author's fix: [`strata-tp2-v0249-prs-two-1080ti-20270102`](../strata-tp2-v0249-prs-two-1080ti-20270102/).
2. **The chunk step-down in `38225c96a` works.** With `--expert-cache 3200` the log says: `chunk=1024 leaves 34 MiB free on CUDA0 (need >= 263 MiB for verifier/drafter/graph headroom): trying a 512-token chunk`, then `serve prefill ready (chunk=512)`. All requests after it were right, in both runs. Only 154 MiB stayed free, so it was tight.
3. The grouped INT8 path ran for all 40 layers, with no FP16 fallback, in every run with the switches.

## P2P
- [harness/p2p_check.cu](harness/p2p_check.cu) writes a pattern on one card, copies it straight to the other and compares every byte on the CPU. 1 MB, 64 MB and 1 GB, both directions: **0 wrong bytes in 6.8 GB.** 6.76 to 6.78 GB/s from 0a to 41, 6.58 to 6.60 back.
- Then one engine run with `STRATA_PEER_NO_P2P=0`. The log says `transport=P2P-direct`. All answers right. The run right after it, without P2P, was about as fast, so we saw no clear gain. One pair is too little to say there is none.
- An earlier P2P run on this box, with a different engine (NemoChonk over two cards, 12-27), hung. So this is not a promise for every engine.

## Slow patches
Twice, in the P2P run and the one after it, writing fell from about 110 to 75 tok/s for the first few answers and then came back to over 100. No other request was running on the box. We don't know why. It hit both modes, so it does not explain the difference between them, but it does mean single runs here can be off by 30%.

At temperature 0 the same request did not always give the same text, in TP=2 without P2P either.

## Not tested
A file of the same size as the PR's own (GSQ-RCO Q4_K_S), contexts other than 131,072, several requests at once, and NVIDIA's own kernel driver.
