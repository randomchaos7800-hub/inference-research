# Chinook v0.9.1 on 2x GTX 1080 Ti (sm_61), 2026-12-09 evening

Context: Chinook issue #3 (github.com/danexpo/chinook). Tag v0.9.1 (cb1b66b), built fresh in `build-chinook-cuda-091` with the same cmake line as v0.9.0 (CUDA 12.9, arch 61, gcc-14). `fnfl-adaptive-test`: 1666 pass, 0 fail. `fnfl-safety state-blob-test`: PASS, 0 failures.
Box: 2x GTX 1080 Ti (10.9 GiB each), Linux, production nvidia_rs left loaded, no fan-curve build. All runs used `-c 32768 -np 1 -t 7`, temperature 0, seed 1, no other flags unless stated. Window 17:19-17:31 PST. Max temperature seen on any card: 71 C.

## Retest: Qwen4-35B-A3B UD-IQ4_NL, two cards, no flags
- Starts in ~21 s. Plan line: `arch=qwen4exp ... cached-TP spec_d=2 (auto) adaptive_d=on lookup=6 ... resident_tp=off (auto) est=13.05/13.05GiB of 10.9/10.9GiB`. Same as v0.9.0.
- 46 requests total (40 mixed with varied prompts, then 3 short + 3 long), 32 short (128 tokens) and 14 long (4.4K to 4.7K-token prompt, 64 tokens).
- **err_all_nan: 0. "error word": 0. HTTP 500: 0. All 46 returned 200.** (v0.9.0 had one "error word 0 = 131072" 500 in about 13 requests.) Not a proof it is gone, but 46 clean requests against about 1 in 13 before.
- Decode short 44.5 / 50.2 / 55.2 tok/s (min / mean / max), long 37.8 / 45.6 / 51.8. Prefill on the 4.4K prompt 855 / 1058 / 1090 (v0.9.0: 874-1056).
- VRAM 10514 MiB on each card. Max 68 C, 300 W. Output coherent.

## One card, Qwen4 (`--fnfl-single-card 0`)
Loads in ~60 s. Plan: `single-card card 0 spec_d=2`. Decode short 29.8 / 38.5, long 31.5 / 38.9 (first run ramps up). Prefill 540 / 597. VRAM 10514 MiB on card 0, card 1 idle (47 C, 25 W). Output coherent. Same as v0.9.0.

## Smoke tests

All models, all prompts via `/completion` at temperature 0 (no chat template), "short" = 11-12 tokens, "long" = 4401 tokens. Two requests each; tok/s are per request.

### gemma4 (gemma-4-26B-A4B-it-UD-IQ4_XS + `-md` mtp Q8_0)
| | two cards | one card |
|---|---|---|
| Loads | yes, ~12 s | **no** |
| CHINOOK_PLAN | `arch=gemma4 ftype=IQ4_XS size=12.6GiB engine=gemma4 spec_d=3 adaptive_d=on` | same plan line with `card 0` |
| VRAM per card | 7732 / 7732 MiB | n/a |
| Decode short / long | 44.7 / 47.1 | n/a |
| Prefill short / long | 46 / 288 tok/s | n/a |
| Coherent | see note | n/a |
- One card refuses late, not at planning: the plan line prints fine (no VRAM estimate, no pre-check), then the load dies with `gemma4: cudaMalloc weights: out of memory` and `llama_server: exiting due to model loading error`, exit within ~4 s. Clean exit, no wedge. (README says it needs 12.65 GiB.)
- Coherence on two cards: with the raw `/completion` prompt the output starts with `<|channel>رأس مال (Capital) is the starting amount of money or assets used to start and run a business...` (short) and ` token_s: 8537 \n <channel|>\n<|channel>thought\n<channel|>The provided text consists of 111 repetitive sections...` (long). That is off-topic and leaks channel tokens, which is expected from a chat model fed without its template. With `/v1/chat/completions` it is on-topic: first lines `<|channel>thought\n* Topic: What a GPU driver does.\n* Format: A short paragraph.` (decode 40.8 short, 51.4 long, prefill 83 short / 288 long on 4.4K). Answer: yes through the chat endpoint, with the thinking-channel tags visible in the text.
- Note: 4.4K prefill is only 288 tok/s on two cards, much slower than Qwen4 (about 1050).

### qwen35 (Qwen3.8-27B UD-Q5_K_M, 18.5 GiB)
| | two cards | one card |
|---|---|---|
| Loads | yes, ~18 s | **no** |
| CHINOOK_PLAN | `arch=qwen35 ftype=Q5_K size=18.5GiB engine=qwen35 spec_d=4 adaptive_d=on host_embd=on (auto) md=bundled` | same with `card 0` |
| VRAM per card | 11112 / 10858 MiB (of 11264) | n/a |
| Decode short / long | 34.4-35.0 / 41.5-41.6 | n/a |
| Prefill short / long | 21 / 182.5 tok/s | n/a |
| Coherent | yes | n/a |
- Two-card output first line: `A GPU driver acts as the essential software bridge between your operating system and the graphics hardware, translating high-level commands from applications...` and long: `The text consists of 111 sequential sections, each describing a numbered quick brown fox jumping over a numbered lazy dog...`.
- One card refuses the same way as gemma: `qwen35: cudaMalloc weight_slab: out of memory`, then exit (after ~5.5 s). Two-card VRAM is within ~150 MiB of the card limit, so there is little headroom.

### qwen35 small (Qwen3.5-2B-Q4_K_M, one card)
| | one card |
|---|---|
| Loads | yes, ~9 s |
| CHINOOK_PLAN | `arch=qwen35 ftype=Q4_K size=1.2GiB engine=qwen35 card 0 spec_d=4 adaptive_d=on` |
| VRAM | 2170 MiB on card 0, card 1 idle |
| Decode short / long | 159.9 / 144.4 tok/s (no draft stats reported) |
| Prefill short / long | 257 / 2150 tok/s |
| Coherent | yes. Output starts `<think>` then `A GPU driver acts as the essential bridge between your graphics card and the operating system...`. The long prompt output starts a `Thinking Process: 1. **Analyze the Request:**` list. |

### inkling2 (Inkling-2-Mini-UD-IQ4_XS, sibling dspark-Inkling-2-Mini-Q8_0 auto-discovered)
| | two cards | one card |
|---|---|---|
| Loads | **no** | **no** |
| CHINOOK_PLAN | `arch=inkling2_loop ftype=IQ4_XS size=14.6GiB engine=inkling2_loop spec_d=4 md=.../dspark-Inkling-2-Mini-Q8_0.gguf (auto)` | same with `card 0` |
| Error | `inkling2: layer 20: missing or unsupported ffn_down_exps` | same |
- The sibling file IS auto-discovered (the plan line shows `md=... (auto)`).
- Cause, found by reading the GGUF: this "UD-IQ4_XS" file is a mixed quant. `ffn_down_exps` is NVFP4 (with `.scale`) in layers 0-19, but **Q5_0 in layers 20, 21 and 22** and IQ4_NL in layer 23. The loader stops at the first one it does not handle, layer 20, so Q5_0 `ffn_down_exps` looks like the unsupported type. Fails in ~5 s, not a memory problem and not card-dependent. No decode numbers.

## Files and checksums
Verified with `sha256sum -c SHA256SUMS`: all four OK. In the model directory:
```
babd1e389d386352f71600765d37390f7dc993fbfad6725caccf996ffe34aecf  gemma-4-26B-A4B-it-UD-IQ4_XS.gguf
6326fb9f5e487aa8dcdd313a091e3c67724cb2a666ec3b7d2895b5b26d93ed1b  mtp-gemma-4-26B-A4B-it-Q8_0.gguf
374970bf6f151fc50da49419751c3e77b82e373a3b9445ded617bd386cd12163  Inkling-2-Mini-UD-IQ4_XS.gguf
3da00cf7c31bbe5662b3c0d373ecf782d74d32ef43990acc158ce60c2add72e0  dspark-Inkling-2-Mini-Q8_0.gguf
```
The Qwen files (`Qwen3.8-27B-UD-Q5_K_M.gguf`, `Qwen3.5-2B-Q4_K_M.gguf` in the model directory, and Qwen4-35B-A3B UD-IQ4_NL) are not in that SHA256SUMS file, so no checksum recorded for them.

## Issues seen
1. inkling2: Inkling-2-Mini-UD-IQ4_XS fails to load on 1 and 2 cards with `layer 20: missing or unsupported ffn_down_exps`. The file has Q5_0 ffn_down_exps in layers 20-22. Needs either Q5_0 support in the inkling2 loader or a different quant. Worth a clearer message naming the tensor type.
2. gemma4 and qwen35-27B on one card die at allocation (`cudaMalloc ... out of memory`) instead of a planner message. The plan line prints with `card 0` and no estimate. Both exit cleanly. A pre-check like the one added for Qwen4 in PR #24 would be friendlier.
3. gemma4 prefill on 4.4K prompts is slow (288 tok/s on two cards) compared with Qwen4 (about 1050) and Qwen3.5-2B (2150).
4. gemma4 with a raw prompt leaks `<|channel>` tokens and starts off-topic; fine through the chat endpoint, mentioned only so nobody reads the raw output as a bug.
5. Qwen3.8-27B two-card VRAM is 11112 MiB on card 0 of 11264, almost no headroom at 32K context.
6. No err_all_nan, no "error word", no HTTP 500 in 46 Qwen4 two-card requests. No Xid, segfault or wedge. The only dmesg lines are `rt RM_ALLOC class=0x40 status=0x51` at the two OOM load failures (expected). No resets, no module swaps, no reboot.
