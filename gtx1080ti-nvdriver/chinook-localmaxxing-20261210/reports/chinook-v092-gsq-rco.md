# Chinook v0.9.2 on ISTA-DASLab Qwen4-35B-A3B GSQ-RCO Q2_K_XL, 2x GTX 1080 Ti (sm_61), 2026-12-10 morning

Context: Chinook issue #4 (github.com/danexpo/chinook), live verification of a checklist. Chinook tag v0.9.2 (84e88c2, still the newest tag), build `build-chinook-cuda-092`. Box: 2x GTX 1080 Ti (10.9 GiB each), production nvidia_rs left loaded. Runs 08:14-08:22 PST. All runs `-c 32768 -np 1 -t 7`, temperature 0, seed 1, raw `/completion`, `cache_prompt:false`, `return_tokens:true`. "short" = 11 tokens, 128 generated; "long" = 4401 tokens (same synthetic 111-section prompt as the earlier reports), 128 generated. Three requests each. Max card temperature: 69 C (limit 85). No Xid, no wedge, no reboot.

## Files
Downloaded to the bench drive. The README says file 2 of 2 is the shared n-gram table, so it is required: BF16 version (40.96 GB) linked as `Qwen4-35B-A3B-GSQ-RCO-Q2_K_XL-00002-of-00002.gguf`. The mtp-patch was not needed (the HF file is the Dec 7 version). mmproj and the Q8_0 n-gram table were not downloaded.
```
a8b4b6a39d44fb17547b1fecf2882d59cd9b49de3c2c67ac666c2cbccfc28de8  Qwen4-35B-A3B-GSQ-RCO-Q2_K_XL-00001-of-00002.gguf  (14,462,927,136 B)
7acac59cc1bc60d702b85cb99bee81f9912a011b91e6051f836af5d45f70ad49  ngram/Qwen4-35B-A3B-ngram-BF16.gguf (40,960,917,696 B)
```
Both match the sha256 shown by Hugging Face.

## 1. Load
| | Chinook v0.9.2, 2 cards | Chinook, `--fnfl-single-card 0` |
|---|---|---|
| Loads | yes, healthy ~40 s (model "loaded in 19 s") | yes, healthy ~42 s |
| VRAM per card (max) | 10516 / 10514 MiB | 10516 MiB on card 0, card 1 idle |
| Errors | 0 `error word`, 0 `err_all_nan`, 0 HTTP 500 (also in all 3 reruns) | same |

CHINOOK_PLAN, 2 cards:
`gpus=2 [0:GTX 1080 Ti 10.9GiB,1:GTX 1080 Ti 10.9GiB] arch=qwen4exp ftype=Q2_K - Medium size=51.6GiB engine=core cached-TP spec_d=2 (auto) adaptive_d=on (auto) lookup=6 (auto) host_embd=off md=bundled/none mmproj=none draft_subset=.../draft-vocab-qwen3.8-flash-next.txt (default) single_resident=n/a resident_tp=off (auto) est=11.16/11.16GiB of 10.9/10.9GiB host_avail=44926MiB host_need=24008MiB host_reserve=1024MiB autoconfig=on`

CHINOOK_PLAN, 1 card: `... engine=core single-card card 0 spec_d=2 (auto) ... single_resident=off (auto) est=21.25GiB of 10.9GiB resident_tp=n/a ...`

One card: it does not refuse. The plan estimates 21.25 GiB of experts etc. against 10.9 GiB, so it runs with `single_resident=off` and the host expert cache, loads, and generates coherent text. Decode is 31-44 tok/s (vs 85-90 on two cards); prefill of 4.4K is 518-582 tok/s.

What the log shows for the checklist items (honest version: only one of the three has its own log line):
- **BF16 PLE table: confirmed.** `FNFL: PLE table: BF16 38.15 GiB converted to Q8_0 20.27 GiB in owned host memory, 17.3 s, 8 threads`, then `PLE warm: the table is resident 100%`.
- **Bundled blk.40 MTP: used, but no explicit "Q4_K to Q8_0" line.** `md=bundled/none` in the plan, and `FNFL: MTP draft routed experts: Q8_0 (the draft file's); packed 408.0 / 408.0 MiB on cards 0 / 1`. The draft works: 70-82% of drafted tokens accepted (short 74/106; long 78/99, 82/99, 79/97). The Q8_0 size and working acceptance are my evidence that the Q4_K to Q8_0 conversion happened; the server does not print it.
- **IQ1/IQ2/IQ3 to Q8_0: indirect only, no explicit line.** The expert-cache class table has `class 1: Q8_0/Q8_0, 1 layer` (matches the single IQ1_S layer in the README histogram) and several classes with `IQ2_XXS/Q8_0`, `IQ2_XS/Q8_0`, `IQ2_S/Q8_0`, `IQ3_XXS/Q8_0` down projections, next to native `IQ3_S`, `IQ2_*` gate/up classes. That pattern is what the conversion rules predict (this is my reading of the class table, not a printed statement).

## 2. Greedy parity with stock llama.cpp (same file, same namespace launcher)
Stock = the llama.cpp source tree (a105b19, master, `qwen4exp` support), `-ngl 99 -fa on`, run with q8_0 KV and also with default f16 KV. Chinook cached-TP uses bf16 KV (no q8 in this mode). Stock is bit-stable across its 3 requests in every config (same MD5).

First differing generated token index (0-based, 128 tokens compared, token ids from `return_tokens`):
| | vs stock f16 KV | vs stock q8 KV |
|---|---|---|
| stock q8 KV vs stock f16 KV (reference noise) | short: 33, long: 2 | |
| Chinook 2 cards, short (3 runs + 3 reruns, all identical text) | **1** | **1** |
| Chinook 2 cards, long (9 runs) | 2 or 17 | 2, 17 or 31 |
| Chinook 1 card, short | 25-26 | 25-26 |
| Chinook 1 card, long | 20 | 2 |

- Short, 2 cards: both start `\n\n` (token 271), then Chinook picks `A` (32) and stock picks `GPU` (48213). Chinook: `A GPU driver is a software component that enables communication between the operating system and the graphics processing unit...`. Stock: `GPU drivers are essential software that enable communication between the operating system and the graphics processing unit...`. Both are fluent and correct, and the text agrees in meaning, but it is not byte-identical, and it differs at the second token.
- Short, 1 card: starts identically to stock (`GPU drivers are essential software that enable communication ...`) and diverges after 25 tokens.
- Long: all variants give a correct summary of the 111 sections; text differs from token 2 on (stock f16 `The provided text consists of ...`, stock q8 `The text consists of ... a section number ...`, Chinook `The text consists of ... a fox number, a dog number, a budget item ...`). Note that stock f16 vs stock q8 KV already differ at token 2 on this prompt, so this prompt is a near-tie prompt.
- Chinook is run-to-run deterministic on the short prompt (same MD5 in 6 of 6 requests on two cards) but NOT on the long prompt: 9 runs gave 6 distinct texts (first difference between runs at token 17 to 32). The 1-card short prompt also changes between runs (3 different texts, diverging around token 25). Speculative decoding with adaptive depth and cached-TP expert swapping are the likely sources; I could not switch them off (`--spec-type none` is accepted but the plan still shows spec_d=2 and drafts still ran), so I cannot say which one it is.
- Verdict: no crash and no garbage; outputs are coherent, but this is not greedy parity. I would not tick "greedy parity" as exact; I would call it "semantically equivalent, diverges from stock at the first or second token on short, with run-to-run variation on long".

## 3. Throughput, 2 cards (tok/s, 3 requests each; first request of a short set includes warm-up)
| | decode short | decode long (4.4K ctx) | prefill short (11 tok) | prefill long (4401 tok) |
|---|---|---|---|---|
| Chinook v0.9.2 | 84.9 / 88.7 / 88.5 | 76.3 / 90.4 / 86.2 | 80 / 96 / 108 | 842 / 1056 / 1051 |
| Chinook v0.9.2, rerun | 69.3 / 87.6 / 86.7 | 49.6 / 72.4 / 64.1 | 50 / 105 / 102 | 832 / 1055 / 1033 |
| Chinook 1 card | 31.3 / 34.4 / 44.2 | 31.0 / 39.5 / 43.6 | 25 / 49 / 50 | 518 / 582 / 580 |
| llama.cpp, q8_0 KV | 52.1 / 56.2 / 56.2 | 50.8 / 52.7 / 52.5 | 80 / 128 / 127 | 1368 / 1450 / 1441 |
| llama.cpp, f16 KV | 57.0 / 57.2 / 57.2 | 53.3 / 54.4 / 54.2 | 95 / 128 / 127 | 1439 / 1460 / 1477 |

- Decode: Chinook with MTP (spec_d=2) is about 1.5-1.6x stock on short prompts (88 vs 56) and 1.5-1.7x on long, but long-prompt decode varies a lot between sessions (50-90 tok/s) because acceptance and text differ.
- Prefill: stock llama.cpp is faster on the long prompt (~1450 vs ~1050 tok/s) on this build.
- VRAM: Chinook 10.5 GiB/card (cached-TP, expert cache fills the rest); stock 6.8-7.3 GiB/card.
- Load: Chinook ~40 s (17 s of it is the PLE BF16 to Q8_0 conversion, page cache warm); stock 9 s.
- Temperature max: Chinook 2 cards 61/67 C and 68/68 C; 1 card 68 C; stock 69/60 C. Max power 300 W.

## Issues seen
1. No printed log line for the MTP Q4_K to Q8_0 conversion nor for the IQ1/IQ2/IQ3 to Q8_0 conversions; only the PLE conversion is logged. A one-line `FNFL:` message per conversion would let people verify this checklist item.
2. Not exact greedy parity vs stock llama.cpp (see section 2); short prompt differs at the second generated token; long-prompt output is not stable run to run in Chinook.
3. `--spec-type none` is accepted but does not turn the draft off (plan still `spec_d=2`).
4. One card is allowed with the host expert cache rather than refused; it works but is slow. This differs from gemma4/qwen35 which refuse cleanly.
5. dmesg shows the same 4 old `RM_ALLOC` lines as before; nothing new. No wedge.

## Summary
Chinook v0.9.2 loads the GSQ-RCO Q2_K_XL file on two 1080 Tis (and on one, via the host expert cache), prints the BF16 PLE conversion, uses the bundled blk.40 MTP draft with 70-80% acceptance, and decodes at 85-90 tok/s short, about 1.55x stock llama.cpp, with 4.4K prefill about 1050 tok/s vs 1450 for stock. Output is coherent but not identical to stock greedy output, and long-prompt text varies between runs. The MTP and IQ-to-Q8_0 conversions are only visible indirectly. No errors, no wedge, 69 C max.
