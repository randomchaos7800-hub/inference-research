# Chinook v0.9.2 on 2x GTX 1080 Ti (sm_61), 2026-12-10 early morning

Context: Chinook issue #3 (github.com/danexpo/chinook). Tag v0.9.2 (84e88c2), built fresh in `build-chinook-cuda-092` with the same cmake line as v0.9.0/v0.9.1 (CUDA 12.9, arch 61, gcc-14; FNFL_PASCAL auto-on). `fnfl-adaptive-test`: 1666 pass, 0 fail. `fnfl-safety state-blob-test`: PASS, 0 failures.
Box: 2x GTX 1080 Ti (10.9 GiB each), production nvidia_rs left loaded, no fan-curve build. All runs `-c 32768 -np 1 -t 7`, temperature 0, seed 1, via `/completion` unless stated. "short" = 11-12 tokens, "long" = 4401 tokens (3930 for Inkling, different tokenizer). Two requests each. Window 04:25-05:02 PST. Max temperature on any card: 77 C (Inkling, 2 cards).

## 1. Inkling-2-Mini-UD-IQ4_XS (+ dspark Q8_0 sidecar): it loads now

| | two cards, default | two cards, `FNFL_INK_DP4A=0` | one card, default | one card, `FNFL_INK_DP4A=0` |
|---|---|---|---|---|
| Loads | yes, ~18 s | yes, ~15 s | yes, ~15 s | yes, ~15 s |
| CHINOOK_PLAN | `arch=inkling2_loop ftype=IQ4_XS size=14.6GiB spec_d=4 md=dspark...Q8_0.gguf (auto)` | same | same with `card 0` | same with `card 0` |
| VRAM per card (max) | 9676 / 8918 MiB | 9660 / 8902 MiB | 10224 MiB on card 0, card 1 idle | 10224 MiB, card 1 idle |
| Decode short | 14.62 tok/s | 13.77 | 5.63 | 5.33 |
| Decode long | 14.90 | 14.94 | no result (timed out) | no result (timed out) |
| Prefill short / long | 33-35 / 53.3 tok/s | 34-35 / 53.3 | 2.5-3.5 / timed out | 2.5-3.5 / timed out |
| Errors | none | none | none | none |

- Sibling auto-discovered (`md=... (auto)` in the plan line). The server log says `dp4a Q8_1 decode GEMVs on` by default, so default = dp4a, `=0` = F32 path.
- Raw `/completion` (no chat template), short prompt, both paths, identical text (same MD5): `Prepare for the NCTI Field Tech IV Exam with comprehensive questions and detailed explanations. Enhance your skills and confidence to excel in the exam!` Fluent English but unrelated to the prompt, which is expected from a chat model fed with no template.
- Long prompt, raw: dp4a `The text consists of 111 sections, each containing a unique sentence with a quick brown fox jumping over a lazy dog, a committee reviewing a budget item, and n...`; F32 `The text consists of 111 sections, each containing a sentence about a quick brown fox jumping over a lazy dog, while a committee reviews budget items and notes...`. Both correct summaries, but **not byte-identical** (they diverge after "each containing a"). Short prompt is identical across the two paths.
- Through `/v1/chat/completions` (two cards, default): coherent and on-topic. Short: `A GPU driver is the software layer that lets your operating system and applications communicate with the graphics processing unit. It translates high-level graphics commands into instructions the GPU...` (decode 16.4 tok/s, prefill 41); 3945-token prompt: starts `<|content_thinking|>The user wants a one-sentence summary of the provided text. Need summarize. The text is a repetitive list of 111 sections...` (decode 16.9, prefill 53.5). Reasoning tags are visible in the text.
- dp4a vs F32: decode within noise on the long prompt (14.90 vs 14.94), dp4a about 6% faster on the short one (14.62 vs 13.77). Prefill identical (53.3).
- One card fits only because the expert cache spills: `expert cache on card 0: 392 slots x 5.2 MiB (2047 MiB) over 18 host-expert layers`. It is slow: decode 5.6 tok/s, and the 3930-token prompt did not finish inside my 300 s client timeout (prefill of the short prompt ran at 2.5-3.5 tok/s, so a 4K prompt would take 20 minutes or more). Server stayed healthy and exited cleanly when stopped. So: loads and decodes coherently on one card, but is not usable for long prompts there.
- No `error word`, `err_all_nan` or HTTP 500 in any Inkling run. Q5_0 `ffn_down_exps` (layers 20-22) loaded without complaint.

## 2. One-card refusals (v0.9.1 died in cudaMalloc): now a clean early refusal

| model (`--fnfl-single-card 0`) | result |
|---|---|
| gemma4 IQ4_XS + mtp | refused in ~1.3 s, before any cudaMalloc |
| Qwen3.8-27B UD-Q5_K_M | refused in ~0.9 s, before any cudaMalloc |

Exact text:
- gemma4: `Chinook VRAM admission refused the launch: gemma4 on 1 GPU needs at least 12.29 GiB per card (weights 12.04 GiB + 0.25 GiB floor, before KV) but the card has 10.9 GiB; drop --fnfl-single-card to split ...`
- qwen35: `Chinook VRAM admission refused the launch: qwen35 on 1 GPU needs at least 16.77 GiB per card (weights 16.52 GiB + 0.25 GiB floor, before KV) but the card has 10.9 GiB; drop --fnfl-single-card to split over 2 car[ds]` (line truncated in my capture at 330 chars).
- Followed by `llama_server: exiting due to model loading error`. No `cudaMalloc` or OOM line, and no `RM_ALLOC` dmesg entry for these two runs (v0.9.1 logged one per OOM). The hint to drop `--fnfl-single-card` is useful.

## 3. `FNFL_PASCAL_SGEMM=1` on two cards

| | gemma4 default | gemma4 SGEMM | qwen35 27B default | qwen35 27B SGEMM |
|---|---|---|---|---|
| Loads | ~12 s | ~12 s | ~21 s | ~15 s |
| VRAM per card (max) | 7732 / 7732 MiB | 7780 / 7780 | 11112 / 10858 | 11160 / 10906 |
| Prefill short | 46-47 tok/s | 46-47 | 21.4 | 21.4 |
| Prefill long (4401) | 287.9 | 283.5 (-1.5%) | 182.4 | **197.9 (+8.5%)** |
| Decode short | 44.75 | 44.73 | 34.30-34.75 | 34.33-34.35 |
| Decode long | 47.15 | 35.3 (see below) | 41.4 | 41.7 |
| Short text identical? | | **yes** (same MD5) | | **yes** |
| Long text identical? | | **no** | | **yes** (same MD5) |

- qwen35 27B: the only place SGEMM paid off, +8.5% prefill on 4.4K (182 to 198 tok/s), and the output is byte-identical to the default path. Costs about 48 MiB more VRAM per card (matches `FNFL_PASCAL_SGEMM_MIB` = 48). Short prompts are not prefill-bound, so nothing changes there.
- gemma4: no prefill gain (288 vs 284 tok/s) and the long-prompt text changes. Default begins ` token_s: 8537 ... The provided text consists of 111 repetitive sections...`; SGEMM begins ` token_s: 111. token_s: 111. ... The provided text consists of 111 sections, each following a repetitive pattern...`. Both are the same kind of raw-prompt noise from a chat model with no template, and both end in a correct summary, but the first token differs, which is what you would expect from FP32-accumulate numerics vs the default path. Decode on the long prompt was slower with SGEMM (35 vs 47 tok/s) but draft tokens were different too (68 drafted / 37 accepted vs 44 / 25), so that follows the different text and is probably not the SGEMM kernel itself. I did not run a chat-endpoint comparison for gemma4.
- I did not put a log line anywhere that proves the SGEMM path was taken (there is none in the server log); the gemma long-prompt text change and the qwen35 prefill gain are the evidence that it was.

## 4. Qwen4-35B-A3B UD-IQ4_NL, two cards, regression check (smoke, 4 requests)

- Starts in ~24 s, `spec_d=2`, VRAM 10514 / 10514 MiB, max 66 C. Decode short 50.1 / 52.1, long 44.1 / 46.5 tok/s. Prefill 4.4K: 878 / 1050 tok/s. Output coherent (`A GPU driver is a software component that allows the operating system to communicate with the graphics processing unit (GPU)...`). 0 error word, 0 err_all_nan, 0 HTTP 500.
- Same as v0.9.1 (decode short 44.5-55.2, long 37.8-51.8, prefill 855-1090). Nothing broke. Only 4 requests, so this says nothing new about the `err_all_nan` rate.

## Files and checksums
`sha256sum -c SHA256SUMS` in the model directory: all four OK (same as the v0.9.1 report).
```
babd1e389d386352f71600765d37390f7dc993fbfad6725caccf996ffe34aecf  gemma-4-26B-A4B-it-UD-IQ4_XS.gguf
6326fb9f5e487aa8dcdd313a091e3c67724cb2a666ec3b7d2895b5b26d93ed1b  mtp-gemma-4-26B-A4B-it-Q8_0.gguf
374970bf6f151fc50da49419751c3e77b82e373a3b9445ded617bd386cd12163  Inkling-2-Mini-UD-IQ4_XS.gguf
3da00cf7c31bbe5662b3c0d373ecf782d74d32ef43990acc158ce60c2add72e0  dspark-Inkling-2-Mini-Q8_0.gguf
```
Qwen3.8-27B-UD-Q5_K_M, and Qwen4-35B-A3B UD-IQ4_NL are not in that file (no checksum).

## Issues seen
1. Inkling one card: loads and is coherent, but uses the host expert cache and is very slow (5.6 tok/s decode, ~3 tok/s prefill); a 4K prompt does not finish in 5 minutes. Not a bug, worth a note in the README.
2. `FNFL_INK_DP4A=0` vs default gives different text on the long Inkling prompt (short is identical). Both correct. Speed difference small.
3. `FNFL_PASCAL_SGEMM=1`: +8.5% prefill on Qwen3.8-27B with identical text; no gain on gemma4 and different long-prompt text. Leaving it off is right for gemma4.
4. The refusal message for qwen35 was cut at the end of the captured line; the full text is in `logs/c092_qwen35_27b_1card.summary`.
5. No Xid, segfault or wedge. No resets, no module swaps, no reboot. The only `RM_ALLOC` dmesg lines on this boot are four old ones; nothing new from tonight (I did not diff the count before the run, so treat this as indicative).

## Summary
v0.9.2 fixes what we hit on v0.9.1. Inkling-2-Mini-UD-IQ4_XS now loads on 1 and 2 cards (Q5_0 works), and gives coherent, on-topic text through the chat endpoint at about 15-17 tok/s on two 1080 Tis; on one card it runs through the host expert cache at 5.6 tok/s and is too slow for long prompts. The dp4a and F32 paths agree on the short prompt and differ slightly (both correct) on the long one, with dp4a up to 6% faster. The one-card gemma4 and Qwen3.8-27B runs now refuse in about a second with a GiB estimate (12.29 and 16.77 GiB vs 10.9) before any cudaMalloc. `FNFL_PASCAL_SGEMM=1` gives +8.5% prefill on Qwen3.8-27B with identical output, nothing on gemma4 (where long-prompt text changes), and costs about 48 MiB per card. Qwen4 on two cards is unchanged from v0.9.1. No wedge, temperature peaked at 77 C, Strata restored and answering.
