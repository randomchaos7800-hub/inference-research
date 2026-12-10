# Chinook v0.9.4 follow-up on 2x GTX 1080 Ti (sm_61), 2026-12-10

Nothing from this pass went to LocalMaxxing.

## Setup
- Tag v0.9.4 (`7a2c0bc`, "skip MTP draft weight loading when drafting is off"), built as `build-chinook-cuda-094` with the same cmake line as 093 and main (CUDA 12.9, arch 61, gcc-14, `-DFNFL_MODEL=qwen4`). `fnfl-adaptive-test` and `fnfl-safety state-blob-test` both pass (state-blob: `PASS 0 failure(s)`). 
- Flags as in the 093 report: `-c 32768 -np 1 -t 7`, `CHINOOK_HOST_RESERVE_MIB=1024`, namespace launcher, temperature 0, seed 1, raw `/completion`. Short = 11 tokens (128 generated), Inkling long = 3930 tokens (64 generated), GSQ long = 4401 tokens (128 generated). 3 requests each. Max card temperature 70 C, no Xid, no errors, no HTTP 500.
- Raw logs and the profile lines are in `logs/v094/` and `logs/f094_*`.

## 1. Inkling-2-Mini UD-IQ4_XS + dspark, two cards, v0.9.4

| Run | Env | Decode short | Decode long | Prefill short / long | VRAM max card 0 / 1 (MiB) |
|---|---|---|---|---|---|
| a | `FNFL_INK_PROFILE=1` | 14.62 / 14.63 / 14.63 | 14.95 x3 | 33-35 / 53.4 | 9676 / 8918 |
| b | `+ FNFL_PASCAL_SGEMM=1` | 14.60 x3 | 15.62 / 15.61 / 15.61 | 33-35 / 53.2 | 9724 / 8966 |
| c | `+ FNFL_INK_DP4A=0` | 13.75 x3 | 14.98 / 14.99 / 14.99 | 33-35 / 53.4 | 9660 / 8902 |

The 093 numbers for a plain run were 14.62 short, 14.95 long, 53.4 prefill, so v0.9.4 is unchanged without the env vars.

Profile lines (verbatim, first short request, then first long request):
```
a short: FNFL inkling2 PROFILE: steps=86 tokens=127 (1.48 tok/step) | lookup 4/11 | dspark 37/100 | avg ms/step: gpu=100.84 host=0.13
a short: FNFL inkling2 PROFILE: dspark avg ms/step: emb=0.11 fwd=3.09 lm=0.96 mk=0.36 | verify=96.32 | ingest=0.13
a long:  FNFL inkling2 PROFILE: steps=296 tokens=444 (1.50 tok/step) | lookup 13/36 | dspark 135/352 | avg ms/step: gpu=102.10 host=0.13
a long:  FNFL inkling2 PROFILE: dspark avg ms/step: emb=0.11 fwd=3.18 lm=0.97 mk=0.36 | verify=97.48 | ingest=0.13
b short: FNFL inkling2 PROFILE: steps=86 tokens=127 (1.48 tok/step) | lookup 4/11 | dspark 37/100 | avg ms/step: gpu=101.01 host=0.14
b short: FNFL inkling2 PROFILE: dspark avg ms/step: emb=0.11 fwd=3.14 lm=0.96 mk=0.36 | verify=96.43 | ingest=0.14
b long:  FNFL inkling2 PROFILE: steps=295 tokens=444 (1.51 tok/step) | lookup 12/33 | dspark 137/351 | avg ms/step: gpu=102.00 host=0.14
b long:  FNFL inkling2 PROFILE: dspark avg ms/step: emb=0.11 fwd=3.22 lm=0.97 mk=0.36 | verify=97.33 | ingest=0.14
c short: FNFL inkling2 PROFILE: steps=86 tokens=127 (1.48 tok/step) | lookup 4/11 | dspark 37/100 | avg ms/step: gpu=107.24 host=0.14
c short: FNFL inkling2 PROFILE: dspark avg ms/step: emb=0.11 fwd=3.14 lm=0.93 mk=0.36 | verify=102.69 | ingest=0.14
c long:  FNFL inkling2 PROFILE: steps=292 tokens=444 (1.52 tok/step) | lookup 21/42 | dspark 131/347 | avg ms/step: gpu=109.13 host=0.14
c long:  FNFL inkling2 PROFILE: dspark avg ms/step: emb=0.11 fwd=3.20 lm=0.94 mk=0.36 | verify=104.51 | ingest=0.14
```
(Full set in `profile_f094_ink_{a,b,c}.txt`: 19 lines each. Adaptive depth ends at about d=1.2 to 1.3 in every run.)

Reading it: the dspark drafter costs about 4.5 ms of a ~100 ms step (emb + fwd + lm + mk); the verify pass is ~96-98 ms, so ~95% of a step. Tokens per step is 1.48-1.52, so decode is about 1.5 / 0.1 s = 14.6-15. `FNFL_INK_DP4A=0` raises verify by ~6 ms and drops short decode to 13.75 (-6%). `FNFL_PASCAL_SGEMM=1` leaves the short run alone (14.60) and gives +4% on the long prompt (15.61 vs 14.95), but the draft counts differ in that run (51 drafted / 26 accepted against 55 / 25), so part of that gain may be draft variation, not the kernel.

P2P check: the startup logs of runs a, b and c contain no line with "peer access" and none with "mapped host memory" (grep, case-insensitive, also for "p2p"). That matches the expectation that P2P is on. The Inkling startup does not print a positive P2P line, so this is absence of a fallback message, not a confirmation line. In the GSQ startup the loader prints `--fnfl-hmix-route peer (default)` and `--fnfl-hc-route peer (default)`.

## 2. Qwen4-35B-A3B GSQ-RCO Q2_K_XL, two cards, v0.9.4 vs main 311235f

Same file and flags as `chinook-main-gsq-report.md` (128 generated, 3 short and 3 long per config).

| | v0.9.4 default | main A (default) | v0.9.4 `--spec-type none` | main B (`--spec-type none`) |
|---|---|---|---|---|
| decode short | 75.8 / 86.4 / 87.3 | 89.1 / 88.2 / 89.6 | 68.0 / 72.3 / 69.8 | 34.5 / 51.6 / 54.1 |
| decode long | 57.9 / 81.8 / 80.8 | 79.6 / 86.6 / 88.8 (first three of six) | 60.6 / 68.2 / 68.4 | 33.6 / 48.0 / 51.8 |
| prefill long (4401) | 763 / 1048 / 1040 | 832 / 1044 / 1072 | 880 / 1061 / 1068 | 870 / 1066 / 1068 |
| VRAM max (MiB, card 0 / 1) | 10516 / 10514 | 10516 / 10514 | 10518 / 10516 | 10518 / 10512 |
| MTP draft lines | `MTP draft routed experts: Q8_0 (Q4_K -> Q8_0 at load); packed 408.0 / 408.0 MiB ... weights 8.787 / 8.785 GiB a card` and `load conversions (draft blk.40): Q4_K -> Q8_0 (19 tensors)` | same | `MTP draft weights: skipped (drafting off); device weights 1.259 / 1.259 GiB a card` (no `load conversions (draft ...)` line) | same lines as A (draft packed, 408 MiB a card) |

Confirmed: with drafting off v0.9.4 prints `MTP draft weights: skipped (drafting off)`. Per card the free memory before the expert pool is 7.178 GiB (v0.9.4, spec off) against 6.748 GiB (main, spec off): 0.43 GiB more, close to the quoted ~440 MiB. But peak VRAM does not drop: 10518 / 10516 MiB with spec off on v0.9.4 against 10518 / 10512 on main. The cached-TP expert pool grows to use the freed memory (5.997 GiB with 7497 slots on main, 6.427 GiB with 8120 slots on v0.9.4), so nvidia-smi sees the same 10.5 GiB. The memory is freed for the cache, not returned to the card.

Decode with spec off is faster on v0.9.4: 68-72 short and 60-68 long, against 52-54 and 48-52 on main (and 63 / 59.6 for main's `--fnfl-deterministic` config). The larger expert cache is a plausible cause; I did not isolate it. Default (MTP on) is about the same, with a slow first request after load in both (75.8 short, 57.9 long on v0.9.4).

Repeatability: the spec-off run had 3 distinct short outputs in 3 requests and 2 distinct long outputs in 3 (main B: 2 and 2). This is one session per config, so a small sample. Default MTP: short 1 distinct (`d829085099`, same as main), long 3 distinct in 3 requests (main A: 1 in 6).
