# Chinook, Strata and llama.cpp on two GTX 1080 Ti, and 36 LocalMaxxing Verified runs -- 2026-12-09/10

**Question:** how does [Chinook](https://github.com/danexpo/chinook), a new inference engine with Pascal support, behave on two used GTX 1080 Ti cards on the open-source nvdriver, how does it compare with [Strata](https://github.com/Niko1221/Strata) and stock llama.cpp on the same files, and do those numbers hold up when taken the way [LocalMaxxing](https://localmaxxing.com) takes them (fixed prompts, 2 warm-up + 3 timed requests, Verified-run checks)?

**Answer (short):**
- **Chinook v0.9.1 to v0.9.4 (and main) ran clean on this box.** No Xid, no wedge, no HTTP 500 and no `err_all_nan` in any run kept here, max 77 C. Version by version it added: Inkling-2-Mini loading (v0.9.2, Q5_0 `ffn_down_exps`), an early one-card refusal with a GiB estimate instead of a `cudaMalloc` failure (v0.9.2), honored `--spec-type none` and printed load conversions (main, PR #29), and skipped draft weights when drafting is off (v0.9.4).
- **Speed, same GGUF, same two cards, LocalMaxxing method.** Qwen4-35B-A3B UD-IQ4_NL: Strata 93.6 / 84.4 tok/s against Chinook 52.7 / 46.7 (reasoning / code prompt), about 1.8x. Adding Chinook's MTP sidecar moved Chinook by +2% / +6%, so the drafter explains almost none of that gap. Qwen4 GSQ-RCO Q2_K_XL (a 14.5 GB file): Chinook 95.8 / 78.4 against llama.cpp 56.5 / 55.8 (1.7x / 1.4x); llama.cpp prefills faster. Qwen3.8-27B Q5_K_M: Chinook 54.7 / 40.6 against llama.cpp 15.2 / 15.1. gemma-4-26B-A4B: llama.cpp 65.4 against Chinook 46.8 / 44.8 (llama.cpp is faster there). Qwen3.5-2B: a tie (about 148-156).
- **Not like for like in two rows**, stated in the table below: Inkling-2-Mini on llama.cpp needed `--n-cpu-moe 20` (experts partly on CPU), and Chinook and Strata ran with their own defaults for speculation and KV (Chinook bf16, Strata int8, llama.cpp f16).
- **Determinism.** With `--fnfl-deterministic`, Chinook gave identical tokens with MTP on and off. Without it we did not see bit-exact output: default MTP differed from no-speculation output on the long prompt from token 102, and a default no-speculation server answered differently on its first request after load than on later ones. All outputs were coherent. One session per config.
- **LocalMaxxing flagged two of our 36 uploads.** Both are the gemma llama.cpp runs: the server rejected 65.4 tok/s as above "the physical decode ceiling of 35.6 tok/s for GTX 1080 Ti". That ceiling appears to use the whole 13.5 GB file size, not the roughly 4B parameters a mixture-of-experts model reads per token. We did not alter anything to get past it; the two runs are on the site as not verified.
- Everything ran on the open-source nvdriver. Nothing here compares against NVIDIA's kernel driver.

## Box and setup
- **Box:** the bench box. 2x GTX 1080 Ti (11 GB each, 10.9 GiB usable), PCIe 3.0 x8/x8 straight off the CPU, i7-9700K, 46 GB RAM, openSUSE Tumbleweed (Linux 7.3.6), open-source nvdriver `nvidia_rs` (the production build, no fan-curve build), NVIDIA 580.178.04 userspace, CUDA 12.9. See [HARDWARE.md](../../HARDWARE.md) and [twocard-27b-speed-20261207/](../twocard-27b-speed-20261207/) for the two-card setup.
- **Engines:** Chinook tags v0.9.1 (cb1b66b), v0.9.2 (84e88c2), v0.9.3 (13efd75), v0.9.4 (7a2c0bc) and main 311235f (includes merged PR #29), all built with the same cmake line (CUDA 12.9, arch 61, gcc 14); Strata v0.2.28 (e654c31), the production binary; llama.cpp a105b19, plain `-fa on`, layer split 1:1.
- **Models:** Qwen4-35B-A3B Unsloth UD-IQ4_NL (+ the Q8_0 MTP sidecar for the rematch); Qwen4-35B-A3B GSQ-RCO Q2_K_XL (ISTA-DASLab, Hugging Face sha256 checked, with its BF16 n-gram file); Inkling-2-Mini UD-IQ4_XS + dspark Q8_0 sidecar; gemma-4-26B-A4B UD-IQ4_XS; Qwen3.8-27B UD-Q5_K_M; Qwen3.5-2B Q4_K_M. Checksums for the four smoke-test files are in [reports/chinook-v091.md](reports/chinook-v091.md); the GSQ-RCO checksums are in [reports/chinook-v092-gsq-rco.md](reports/chinook-v092-gsq-rco.md).
- **Method for the 36 uploads:** [METHOD.md](METHOD.md). In short: fresh server per row on the bench, context 32768, temperature 0, batch 1, the two canonical LocalMaxxing prompts, 2 warm-up and 3 timed requests, 384 max output tokens, median reported, a dry-run against LocalMaxxing's validator first, and a real submit only when the dry-run said Verified.

## LocalMaxxing: head to head (same GGUF, same cards, same context, same prompts)

Each cell is reasoning-v1 / code-v1. Decode is the client-side tok/s. **Prefill and TTFT here are on a roughly 270-token prompt and are mostly fixed start-up cost for the Qwen4 rows; they understate prefill speed.** The 4.4K-token prefill figures in the reports are the better prefill measure. Full table with TTFT, peak VRAM, speculative acceptance and every run URL: [reports/localmaxxing-rerun.md](reports/localmaxxing-rerun.md). All run IDs: [localmaxxing/runs.tsv](localmaxxing/runs.tsv).

| Model, cards | Engine | Decode tok/s | Notes |
|---|---|---|---|
| Qwen4-35B UD-IQ4_NL, 2 | Strata 0.2.28 | **93.6 / 84.4** | MTP drafter, KV int8; acceptance 90% / 79% |
| | Chinook main, defaults | 52.7 / 46.7 | n-gram lookup only (no MTP sidecar loaded by default), KV bf16 |
| | Chinook main + MTP sidecar | 53.8 / 49.6 | rematch run after the first pass; Strata is 1.74x / 1.70x faster |
| Qwen4-35B UD-IQ4_NL, 1 | Strata 0.2.28 | **75.2 / 66.3** | |
| | Chinook main, defaults | 46.6 / 41.3 | host expert cache; TTFT about 2 s |
| | Chinook main + MTP sidecar | 46.1 / 43.6 | |
| Qwen4-35B GSQ-RCO Q2_K_XL, 2 | Chinook main | **95.8 / 78.4** | bundled MTP head + lookup; 10.5 GiB per card |
| | llama.cpp a105b19 | 56.5 / 55.8 | no speculation, KV f16; prefill 822 / 683 against Chinook 387 / 328; about 7 GiB per card |
| | Strata | no run | its engine has no GPU kernels for the IQ1_S/IQ2_XXS layers |
| Qwen4-35B GSQ-RCO Q2_K_XL, 1 | Chinook main | 52.6 / 47.1 | |
| Qwen3.8-27B UD-Q5_K_M, 2 | Chinook main | **54.7 / 40.6** | bundled MTP head; only about 150 MiB of VRAM headroom per card |
| | llama.cpp a105b19 | 15.2 / 15.1 | no speculation |
| gemma-4-26B-A4B UD-IQ4_XS, 2 | llama.cpp a105b19 | **65.4 / 65.4** | no speculation; **not verified by the server** (decode ceiling check, see above) |
| | Chinook main | 46.8 / 44.8 | MTP + lookup, acceptance 81% / 71% |
| Inkling-2-Mini UD-IQ4_XS, 2 | Chinook main | **21.6 / 19.5** | dspark drafter; everything on the GPUs |
| | llama.cpp a105b19 | 10.5 / 10.6 | **not like for like**: whole-model-on-card-0 loader, so `--n-cpu-moe 20` (experts partly on CPU) |
| Inkling-2-Mini UD-IQ4_XS, 1 | Chinook main | 7.3 / 6.9 | host expert cache, TTFT 28-34 s; 1 warm-up instead of 2 |
| Qwen3.5-2B Q4_K_M, 1 | Chinook main | 149.0 / 155.9 | speculation accepted only 9% / 25% |
| | llama.cpp a105b19 | 147.6 / 147.7 | prefill 3426 / 3143 against Chinook 2416 / 2050 |

### Caveats that matter when reading the table
- **Defaults against defaults, not engine ceilings.** The engines ran what they do out of the box on these files: Chinook bf16 KV and its own speculation (adaptive depth, nominal maximum 2 to 4), Strata `--spec 2` with MTP and int8 KV, llama.cpp f16 KV and no speculation. The Chinook + MTP rematch was run specifically to check whether the missing drafter explains the Qwen4 gap; it explains roughly none of it. Chinook's counters do not separate MTP drafts from lookup drafts, so the share of acceptance that comes from the sidecar is not known, and the remaining gap also includes Strata's int8 KV and scheduling.
- **Speculation depth is adaptive.** LocalMaxxing's check wants one `specNumTokens`; for adaptive engines we sent the observed mean drafted tokens per verify step (rounded), and omitted it where even that did not fit. That describes what ran; it is not a tuned value. The nominal maximum is in each posted run's notes.
- **Short-prompt prefill.** See above: the Qwen4 rows understate prefill. On the 4.4K-token prompt of the earlier reports Chinook prefilled at about 1050 tok/s on two cards (UD-IQ4_NL and GSQ-RCO), Strata about 880 on one card, llama.cpp about 1450 on GSQ-RCO. Those long-prompt figures come from earlier Chinook versions than the uploaded rows.
- **The gemma ceiling flag.** LocalMaxxing's dry-run does not run the decode-ceiling check; the real endpoint does. We submitted honestly and left the two flagged runs on the site as not verified. The 35.6 tok/s ceiling is close to the 1080 Ti's 484 GB/s spec-sheet bandwidth divided by the 13.5 GB file (our guess at their formula; it is not documented). 65.4 tok/s on a dense model of that size would need about 880 GB/s, which one 1080 Ti cannot do, so the model must read much less per token (a mixture of experts with about 4B active parameters of 26B).
- **One session per config.** Each uploaded row is one fresh server, 5 requests per prompt. The three timed requests of each row (decode and TTFT per request) are in `localmaxxing/cli-logs/`; the uploaded body carries the median.

## Chinook, version by version

Reports, in order. All were run on the same two cards with `-c 32768 -np 1 -t 7`, temperature 0, seed 1.

| Report | What it covers | Headline |
|---|---|---|
| [chinook-v091.md](reports/chinook-v091.md) | v0.9.1 retest and smoke tests of five models | Qwen4 two cards: 46 requests, 0 errors, decode 44.5-55.2 short, 37.8-51.8 long, prefill 855-1090 (4.4K). gemma4 and Qwen3.8-27B need two cards and died in `cudaMalloc` on one; Inkling-2-Mini failed to load (`layer 20: missing or unsupported ffn_down_exps`, a mixed-quant file) |
| [chinook-v092.md](reports/chinook-v092.md) | v0.9.2: Inkling, one-card refusals, `FNFL_PASCAL_SGEMM` | Inkling loads: 14.6 tok/s on two cards, 5.6 on one (not usable for long prompts). One-card gemma4 and 27B now refuse in about a second with a GiB estimate. SGEMM: +8.5% prefill on Qwen3.8-27B with identical text, nothing on gemma4 |
| [chinook-v093.md](reports/chinook-v093.md) | v0.9.3 against v0.9.2 on Inkling | No change on two cards (14.62 vs 14.62 short, 53.4 prefill); one card +2.8% decode, one fewer layer on the host |
| [chinook-v092-gsq-rco.md](reports/chinook-v092-gsq-rco.md) | v0.9.2 on the Qwen4 GSQ-RCO Q2_K_XL file | 85-90 tok/s short on two cards, about 1.55x llama.cpp; 4.4K prefill about 1050 vs 1450 for llama.cpp. Coherent but not greedy-identical to llama.cpp (differs at the second token on the short prompt) |
| [chinook-main-gsq-rco.md](reports/chinook-main-gsq-rco.md) | main 311235f (PR #29) on the same file | `--spec-type none` honored; conversions logged; MTP gives about 1.4x over the deterministic no-spec baseline; bit-exact only with `--fnfl-deterministic` |
| [chinook-v094-followup.md](reports/chinook-v094-followup.md) | v0.9.4: Inkling profile, GSQ-RCO VRAM with drafting off | Inkling step is about 100 ms of which verify is about 96; P2P looks on. Drafting off frees 0.43 GiB a card but peak VRAM does not drop (the expert cache takes it); decode with spec off 68-72 vs 52-54 on main |
| [localmaxxing-rerun.md](reports/localmaxxing-rerun.md) | the 36 uploads, skipped rows and why, problems found | see above |

## Not here, and why
- **Raw bench logs in full.** [logs/](logs/) holds the per-run `.summary` files (plan line, per-request timings, VRAM, temperature, error counters) and the v0.9.4 profile output. The full server logs (up to 90 KB each) and the `nvidia-smi` traces are kept locally.
- **The upload wrapper.** `lmx-submit.py` and `lmx-post.py` are thin Python wrappers around the public `lmx` CLI that add the dry-run gate and the observed-depth option; they read the LocalMaxxing key from a local vault, so they are not published. What they sent is: [localmaxxing/posted/](localmaxxing/posted/) holds the exact JSON body of each of the 36 uploads (no key; the key is a header).
- **Unposted reply drafts.** The reports were written as replies to Chinook issues #3 and #4; the draft comments were cut from the copies here.
- **Per-card sampler traces** behind each row's peak VRAM and power figures.

## Files
- [METHOD.md](METHOD.md) -- LocalMaxxing Verified runs against our own method, and what we changed
- `reports/` -- seven reports (above)
- `logs/*.summary` -- per-run bench summaries named like the reports' labels (`c091_*`, `c092_*`, `c093_*`, `gsq_*`, `main_*`, `f094_*`, `c5`-`c7`, `c18`, `t_gsq_strata_*` for the two Strata GSQ-RCO load attempts that failed); `logs/v094/` the v0.9.4 profile lines and run output
- `localmaxxing/runs.tsv` -- run IDs, URLs and Verified status for all 36 uploads
- `localmaxxing/posted/<label>/<prompt>.json` -- body sent to LocalMaxxing; `dryrun-verdicts/` -- the validator's verdict before each submit; `cli-logs/` -- the `lmx` CLI output (warm-up, canonical prompt hash, served-model detection); `launch-commands/` -- the server command for each row; `skipped.tsv`; `hardware.json`

Paths in these files were shortened to `~/`, and addresses and the host name were replaced with placeholders. Numbers are untouched.
