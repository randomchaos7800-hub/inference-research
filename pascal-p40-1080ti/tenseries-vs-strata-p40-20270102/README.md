# Tenseries against Strata on one Tesla P40, 2027-01-02

**Question:** [Tenseries](https://github.com/LeSnekAuChocolat/Tenseries) is an engine written for old Pascal cards. Its author tested a Quadro P6000, not a P40. Does it work on a P40, and is it faster than Strata on the same model files?

**These are not our production files.** Tenseries can't load ours, so both engines ran files it can load. What our own setup does is in a separate table below.

**Short answer**
- **It works on the P40**, on the open nvdriver, and the author's numbers hold up: about 1,570 tok/s reading and 80 writing on Qwen4 35B (they say 1,600 and 90 to 94).
- **Qwen4 35B: Tenseries wins.** Reading is about 70% faster, writing about 50% faster with drafting off and 18% faster with drafting on.
- **NemoChonk 95B, same file: split.** Tenseries reads almost six times faster (about 680 against 118 tok/s). Strata writes faster (42 against 31 to 35).
- **Strata with our own 95B pack writes faster again:** 52 tok/s with drafting, and reads at about 290. Tenseries reads more than twice as fast as that, but can't load the pack.
- **One wrong answer that repeats:** asked to "Reply with the single word: ready", Tenseries refused every time on Qwen4 ("I'm sorry, but I can't comply with that request"). Strata answered it. 18 other short questions were right on both.

## Setup
- Tesla P40 24 GB, clocks at 1531 MHz in every run, at most 36 C. Threadripper 1920X, 62 GB RAM, no swap. nvdriver v3.6.10 (open Rust kernel driver) with NVIDIA's 580.178.04 userspace.
- **Tenseries** commit `c1ce77b` (v0.5.0 plus README changes), built from source, engine programs started directly. Its installer and control program were not used. Checksums: `pe-qwen4-sm61` `fb18815a...`, `pe-nemo-sm61` `2072d076...`.
- **Strata** v0.2.49, engine 0.1.101, official CUDA 12 packages, no speed switches unless named.
- One request at a time, temperature 0, 65,536 context, text only. Speeds are measured by the same client from the answer stream, not taken from either engine. Writing is five prompts of up to 256 tokens, reading is four prompts of 4K to 29K tokens with a key code hidden in the middle.
- A small Qwen4 server kept running on another card in the same PC. It got a short job about every 15 minutes, so a few runs shared the CPU with one. Our 95B server was off.

**Files**
- Qwen4: ISTA-DASLab GSQ-RCO IQ3_XXS with the Q8_0 n-gram table. Strata used its own copy of that file: 881 of 911 tensors are byte-identical, and the other 30 are the drafting layer.
- 95B: ISTA-DASLab GSQ-RCO IQ3_S, **changed by us.** Tenseries stops on it with `unsupported weight type 30`, and then `0`. We stored 104 matrices (BF16 and F32) as Q8_0 with [bf16q8.py](harness/bf16q8.py). Everything else is unchanged, and both engines ran the changed file.

## Qwen4 35B, tok/s, runs in the order Strata, Tenseries, Tenseries, Strata

| | Writing, median of 5 per run | Reading 4K | Reading 14K | Reading 29K |
|---|--:|--:|--:|--:|
| Tenseries, drafting off | 80.4, 80.5 | 1,536 to 1,609 | 1,570, 1,582 | 1,576, 1,582 |
| Strata, drafting off | 49.6, 56.1 | 910 to 943 | 909, 906 | 894, 890 |
| Tenseries, drafting on | 86.0, 86.1 | 1,532 to 1,611 | 1,572, 1,585 | 1,577, 1,582 |
| Strata, drafting on | 72.9, 72.9 | 910 to 956 | 909, 905 | 890, 887 |

- Two more Tenseries runs just before this gave the same (80.3 and 80.4 writing).
- Strata's first prompts after a start were slower (40 to 50 tok/s), later ones 56. That is why its two medians differ.
- Peak power: about 195 W for Tenseries, 243 W for Strata.
- Strata is not built to run this file without drafting, so "drafting off" there means no draft head and no text lookup.

## NemoChonk 95B, the same changed IQ3_S file, tok/s

| | Writing, median of 5 per run | Reading 4K | Reading 14K | Reading 27K |
|---|--:|--:|--:|--:|
| Tenseries | 30.9, 35.1, 32.4 | 672 to 716 | 651, 678 | 638, 661 |
| Tenseries, `PE_ACT8=1` (rougher rounding on the CPU) | 46.7 | 719, 723 | 684 | 665 |
| Strata | 42.6, 42.4 | 118 | 118 | 117 |
| Strata, `NCX_TRUNK_DP=1 NCX_EXP_I8=2` | 42.3 | 118 | 118 | 117 |
| Strata, the same plus drafting (DMTP-5) | 46.0 | | | |

- The model doesn't fit on the card. Tenseries kept about 8,250 of 14,336 experts there.
- Tenseries records which experts were used and places them better at the next start, so its first run is its slowest start. Its writing speed varied a lot by prompt, from 28 to 52 tok/s. Our `PE_ACT8=1` run came after others, so part of its gain may come from that record.
- Slow reading of GGUF files on Pascal is a known gap in Strata: [PR #12173](../pr12173-prompt-speed-20261228/) about doubled it in our test and was not in this version.
- **Thinking:** with thinking switched off in the request, Strata answers at once. Tenseries still thinks first, because its template has no "off". At our limit of 500 tokens it never got to the answer on the long prompts. With 3,000 it found all four key codes, after 750 to 1,430 tokens.

**The author's own 95B file** (GSQ-RCO IQ2_XXS, 28.2 GB, smaller and rougher): Tenseries writes 52.7 and 53.0, reads 696 to 762. Strata refuses it (`unsupported gguf dtype 13 for output.weight`), so there is no comparison. The exact revision the author pins is gone from Hugging Face; we used the current one (sha256 `000b3b54...`), 5,280 bytes larger.

## What we normally run, for scale

| Strata, NemoChonk Compact pack with DMTP-5 drafting | Writing | Reading 4K to 27K |
|---|--:|--:|
| engine 0.1.101 | 52.4 | 287 to 298 |
| engine 0.1.96 (our production version) | 52.8 | 288 to 298 |

## Answers
- **Qwen4:** three known-answer questions and four hidden key codes, right in every run on both engines. 18 short questions: both 18 of 18. "ready": Strata right every time, Tenseries wrong every time, also when asked again in the same session. We don't know why. The weights are the same, so it comes from the arithmetic or the prompt handling.
- **95B:** three known-answer questions right on both. Key codes: Strata 4 of 4 in every run, Tenseries 4 of 4 once the token limit was high enough.
- This is a small check, not a quality benchmark.

## Problems along the way
- **Building on openSUSE:** ten links in the Ubuntu system folder their toolchain unpacks are absolute and had to be made relative ([list](harness/sysroot-relinks.txt)). Source untouched.
- **Our mistakes, runs repeated:** Strata's first Qwen4 start failed on our "drafting off" setting. Four starts failed because Strata refuses a port the previous server has only just left. Our first 95B drafting run (`s-n-draft`) never drafted, because a switch was missing; `s-n-dmtp5` replaces it.
- No driver faults in about two hours.

Not tested: several requests at once, pictures, temperature above 0, context above 65,536. [harness/](harness/) has the scripts, `runs/` every answer, log and one-second card readings. Card IDs are removed.
