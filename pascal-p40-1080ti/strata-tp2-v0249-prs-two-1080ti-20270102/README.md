# Three Strata two-card PRs on two GTX 1080 Tis: #13287, #13211, #13212, 2027-01-02

**Question:** on v0.2.49, do @ibbobud's three follow-ups to [#12914](https://github.com/Niko1221/Strata/pull/12914) help on two 11 GB cards? They measured two TITAN Xp (12 GB) with a smaller file.

**Short answer**
- **All three work and each helps a little.** 14 starts, 126 requests, every check answer right, no crash, no driver fault.
- **[#13287](https://github.com/Niko1221/Strata/pull/13287) (memory sizing): the first card holds 3,447 experts instead of 2,763.** Writing code goes from 83 to 93 tok/s, prose from 83 to 87, reading about 6% faster.
- **[#13211](https://github.com/Niko1221/Strata/pull/13211) (`STRATA_TP2_PREFILL_I8=1`): reading 30% faster,** 393 to 512 tok/s. Writing unchanged.
- **[#13212](https://github.com/Niko1221/Strata/pull/13212) (`STRATA_TP2_PER_LAYER_SPLIT=1`) does nothing in a normal start with this file,** because Strata replaces the expert profile the switch needs. With that replacement turned off it reads 11% faster, but the whole setup is then slower than leaving the switch alone.
- **With #13287, two cards working on every layer (TP=2) write faster than the normal layer split** here: 93 against 86 on code, 87 against 75 on prose. Layer split still reads two to three times faster (868 and 1,370 tok/s).

## Results, tok/s, every run shown

Card 41 at 1,582 MHz unless marked, see "Clock".

| Setup | Experts, card 1 + card 2 | Writing code | Writing prose | Code, temp 1.0 | Reading 4.2K (2 prompts a run) | Reading 17.7K |
|---|--:|--:|--:|--:|--:|--:|
| TP=2, v0.2.49 behaviour | 2,763 + 4,897 | 82.7 (85.7*) | 83.4 (87.7*) | 80.2 (82.5) | 395, 393 (419*, 413*) | 401 (401) |
| **TP=2, #13287** | **3,447 + 4,835** | **93.3, 92.6** | **86.8, 87.1** | 88.1, 89.7 | 422, 415, 419, 416 | 427, 426 |
| **TP=2, #13211 switch on** | 2,723 + 4,857 | 83.9, 83.4 | 87.5, 87.3 | 77.3, 76.3 | **513, 507, 513, 516** | **513, 520** |
| TP=2, #13212 switch on, but ignored | 2,763 + 4,897 | 83.5, 82.9 | 83.7, 83.2 | 81.0, 80.9 | 395, 390, 394, 393 | 401, 401 |
| Layer split, chunk 4096 | 7,960 in total | 86.4 (90.9*) | 74.9 (79.9*) | 81.8 (88.0*) | 876, 859 (857*, 846*) | 1,370 (1,397*) |

\* card 41 was still clocking up to 1,987 MHz for all or part of that request.

**#13212 with the profile replacement off** (`STRATA_NO_STRP_PROFILE=1`), 2,758 + 4,893 experts:

| | Writing code | Writing prose | Code, temp 1.0 | Reading 4.2K | Reading 17.7K |
|---|--:|--:|--:|--:|--:|
| Switch off | 73.2, 73.8 | 65.5, 65.8 | 67.3, 67.7 | 293, 295, 293, 291 | 305, 302 |
| Switch on | 79.7, 77.8 | 67.3, 66.5 | 73.0, 72.4 | 328, 326, 327, 325 | 336, 336 |

`python3 harness/sumtc.py logs/result-*.json` prints the main numbers.

## Why #13212's switch is ignored
The switch needs a profile ordered expert by expert, which is what the `expert-profile-40x256.bin` we ship to the engine is. But the `q4_lite` build swaps that plain profile for its calibrated one at start: `L7: upgraded uniform expert profile -> calibrated STRP (.../qwen4_strp_ranks.bin)`. The calibrated one isn't in that order, so the next line says `STRATA_TP2_PER_LAYER_SPLIT=1 ignored: need an expert-major profile and an even layer count (n_layers=40, expert_major=0)`. Our first two runs with the switch are therefore just two more baseline runs, and they match it.

The same swap is in our [01-01 logs](../strata-tp2-pr12914-two-1080ti-20270101/).

## Answers
- The switch of #13211 changes long answers at temperature 0, as its author says. The short checks stayed right.
- #13287 also gave different long texts than the baseline at temperature 0. It is a different build with more experts on the card. We didn't look into why.
- Two runs of the same setup didn't always give the same text at temperature 0 either.

## Clock
Card 41 clocks up to 1,987 MHz while cool and settles at 1,582 MHz after a minute or two of work. That happened during the first TP=2 run, so that run is partly faster for a reason that has nothing to do with the software. We compare with the second one, and the two runs with the ignored switch confirm it. The other card stayed near 1,987 throughout. Once a second in `logs/clocks-*.csv`.

## Setup
- Threadripper 1920X, 62 GB RAM, no swap, two GTX 1080 Ti 11 GB (sm_61), no display. One at PCIe Gen3 x8 ("0a"), one at x16 ("41"). Everything else on the box was off.
- nvdriver v3.6.10 (open Rust kernel driver) with NVIDIA's 580.178.04 userspace. Not NVIDIA's own kernel module.
- Two builds, both on v0.2.49 (`3a78c82f1`), `q4_lite`, sm_61, CUDA 12.9:
  - #13211 (`7070f72c0`) and #13212 (`ecf8a8281`) together, switches off by default. Sha256 `3403d114221753e3...`. The baseline is this build with both switches off.
  - #13287 (`d01e85f50`) alone. Sha256 `527c38218ccfc209...`.
- Qwen4-35B-A3B **UD-IQ4_NL, 21.6 GB, our production file, which does not fit on the cards.** The PRs were measured with GSQ-RCO Q4_K_S.
- `--tp 2` forced through `STRATA_TP=2`, `--prefill 2048`, 131,072 context, int8 KV, `--expert-cache auto`, MTP drafting, one request at a time. The engine read in chunks of 512 in every TP=2 run.
- Temperature 0 except where marked. Order: layer split, baseline, #13211, #13212, #13287, #13287, #13212, #13211, baseline, layer split. Then the four profile runs: off, on, on, off.

## Not tested
#13211 and #13212 switched on together, #13287 with either of them, other files, other contexts, several requests at once.
