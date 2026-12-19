# Cascade-3 30B-A3B: a custom 4-bit GGUF (v2), measured against BF16

2026-12-19. Bench box (`cha0tikbench`), **CPU only**: no GPU, no production Qwen4, no Strata. Nothing uploaded to Hugging Face from this run. This is our **first attempt at a custom quant**; see "What we are unsure about".

llama.cpp `79513e8` (CPU build, `~/llama.cpp-cascade3`; `llama-imatrix` target built for this run). Model `nvidia/Nemotron-Labs-Cascade-3-30B-A3B` rev `69f8b672`; BF16 GGUF from the v1 receipt (`../cascade3-gguf-20261218/`).

## Result (KLD vs BF16, wikitext-2 **test**, 40 chunks x 512)

Same saved BF16 logits for every row (`--kl-divergence-base`). Lower KLD is better. +/- are the tool's standard errors.

| file | size (bytes) | GiB | mean KLD | p99 KLD | median KLD | same top token | PPL (BF16 = 8.7742) | PPL ratio |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| v1 Q4_K_M (plain, ours) | 24,515,137,440 | 22.83 | 0.1500 +/- 0.0025 | 1.177 | 0.0768 | 83.76 +/- 0.37 % | 8.9253 | 1.0172 |
| **v2a** IQ4_NL experts + imatrix | 18,898,099,296 | 17.60 | **0.0583 +/- 0.0013** | 0.563 | 0.0242 | **89.51 +/- 0.30 %** | **8.8323** | **1.0066** |
| v2b IQ4_NL experts, no imatrix | 18,898,099,104 | 17.60 | 0.0590 +/- 0.0011 | **0.528** | 0.0266 | 89.84 +/- 0.30 % | 8.9403 | 1.0189 |
| JLuethe mixed (Q4_0 experts, no imatrix) | 18,898,091,424 | 17.60 | 0.0901 +/- 0.0018 | 0.846 | 0.0372 | 87.80 +/- 0.32 % | 8.8405 | 1.0076 |

What it says, plainly:
- **v2a and v2b both cut mean KLD by about 60 % vs v1** (0.150 to 0.058) and are 5.2 GiB smaller. Same-top-token goes from 83.8 % to about 89.5 %.
- **The imatrix did not help KLD**: v2a 0.0583 vs v2b 0.0590 is inside the error bars; p99 and same-top are slightly *better* without it. Only PPL differs (v2a 8.832 vs v2b 8.940, ratio 1.007 vs 1.019), and the PPL standard error on 40 chunks is about 0.24 on the absolute value (the ratio error is about 0.004). So we can claim imatrix helped wikitext PPL a little, and nothing else. Our workload-heavy calibration text may not match wikitext test.
- **The gain over JLuethe's file comes from the type (IQ4_NL vs Q4_0), not from the imatrix**: v2b has no imatrix and still beats his Q4_0 on mean KLD (0.0590 vs 0.0901) at the same size. His file's PPL ratio is as good as v2a's (1.0076 vs 1.0066), so PPL alone hides the difference; KLD and same-top show it.
- His own README reports mean KL 0.0892 on wiki, which our 0.0901 reproduces (different BF16 file/chunk set, so near-agreement is a good sign for both pipelines).
- Recommended file: **v2a** (best mean KLD / PPL, same size as v2b). v2b is statistically a tie on KLD, so if you want a file with no calibration dependence, v2b is just as defensible.

## JLuethe's mixed GGUF (third-party comparison)
Credit: **JLuethe** (HF `Jpluethe`). He published the Q4_0-experts + Q8_0 mixed layout first and found the same 256-block fallback problem independently; our v2 layout is the same idea with IQ4_NL.
- Model: <https://huggingface.co/Jpluethe/Nemotron-Labs-Cascade-3-30B-A3B-GGUF> (file `cascade-3-Q4_0-experts-Q8_0.gguf`, repo rev `9f05e941b64ea074ffef4bc4db71739ec5228a4d`)
- Notes: <https://github.com/JLuethe/nemotron-cascade-3-snapdragon>
- sha256 `7c339b1f80e0087f77f35e75eaf4479d0970d4ee775e9390a2b93e7483548b48` (matches his SHA256SUMS and the HF LFS hash). Downloaded resumably with curl, nice/ionice, CPU only.
- He made it from his own BF16 GGUF with llama.cpp `59b7165`, no imatrix. We measured it unmodified against **our** BF16 logits.

## Per-tensor type map (full list: `tensor-type-maps.txt`, from the GGUF headers)
| tensor group | v1 Q4_K_M | v2a / v2b (ours) | JLuethe mixed |
|---|---|---|---|
| routed experts `ffn_up_exps` / `ffn_down_exps` (46) | 35 Q5_0, 11 Q8_0 | **IQ4_NL** x46 | **Q4_0** x46 |
| shared experts `ffn_*_shexp` (46) | Q5_0 / Q8_0 mix | Q8_0 | Q8_0 |
| `ssm_in` / `ssm_out` (23+23) | Q5_0 / Q4_K | Q8_0 | Q8_0 |
| `attn_q/k/v/output` (24) | Q5_0, Q4_K, 2 Q8_0 | Q8_0 | Q8_0 |
| `token_embd` | Q5_0 | Q8_0 | Q8_0 |
| `output` | Q8_0 | Q8_0 | Q8_0 |
| norms, router `ffn_gate_inp`, biases, `ssm_a/d/conv/dt` | F32 (237) | F32 (237) | F32 (237) |

Type totals: v1 `F32:237 Q5_0:110 Q4_K:29 Q8_0:25`; v2a/v2b `F32:237 Q8_0:118 IQ4_NL:46`; JLuethe `F32:237 Q8_0:118 Q4_0:46`. **The only design difference between his file and v2b is Q4_0 vs IQ4_NL** (v2a adds the imatrix). Both are 4.5 bpw 32-weight-block types, which is why they fit widths 2688 and 1856 where the 256-weight K-quants do not. Token_embd and output: Q6_K does not fit width 2688, so Q8_0.

## sha256
| file | sha256 |
|---|---|
| v2a `v2a-IQ4NL-imat.gguf` | `197182b1159bdb18e22fd8f8d5277d68ae6b228bde7d06b338a028ac77eefe69` |
| v2b `v2b-IQ4NL-noimat.gguf` (deleted from bench after measuring) | `bfd2fab3f704b19a392d8ceaafe264e9bdba3745e2373f6a9162de26d091ecbd` |
| `imatrix.gguf` (110,629,120 B) | `b3d015f2b77b8dc39c62658ed986c90021275c769bdb624be6e967ad8724bbc8` |
| `calib/calib.txt` (copy in this dir) | `5f694f57b6fec44066514fc322462bf38b51ec1c09c4e1277128f4cb38f2ef69` |
| `calibration_datav3.txt` | `200e109bcd2b599fabcceaada7f52bbd1e7c8f9ae030b8dc59c011de039a8026` |
| v1 Q4_K_M | `f09ea280ea0b8e9dfa3183ee36c4d192d531bff218c2e46f2c06b663e41b7b96` |
| BF16 | `9db4db8f013597c9b3fdff6ce0bb70e3a6abfce64e30c9f8a8cb5929d453e4ab` |

On the bench: `~/models/cascade3/v2/v2a-IQ4NL-imat.gguf` (kept), `imatrix.gguf`, BF16 and v1 (kept). v2a was not uploaded.

## Calibration text (`build_calib.py`, output `calib/calib.txt`, 361,963 chars)
Mixed, interleaved item by item, about 2 KB blocks:
- **workload** (181,621 chars): the harness from `../mistral5-nano-quality-20261218/harness/`: all 20 prompts in `tasks.json` + 12 in `hard/tasks.json`, each wrapped in ChatML-style system/user text (system = `soul.md`) and, where available, followed by the reply a Q4 model gave on that task (`raw/ab20*_q4_nothink.jsonl`); a plain-system copy of every prompt; `scenarios.py` in 2 KB pieces; `soul.md`. Items capped at 3,500 chars.
- **calibration_datav3.txt** from bartowski's gist (<https://gist.github.com/bartowski1182/eb213dccb3571f863da82e99418f81e8>), 90,000 chars (45 random 2 KB blocks) of its 279,515.
- **wikitext-2-raw TRAIN** (ggml-org/ci copy, as in v1), 90,000 chars (45 blocks from a random 400 KB window, seed 1219). The KLD set is the wikitext **test** split, so no overlap.
- `--parse-special` was NOT set (llama-imatrix default), so the `<|im_start|>` markers were tokenized as plain text, not special tokens. A mistake in the calibration design; the effect is unknown.

## Commands
```
# imatrix (BF16, CPU, 6 threads, nice 15 / ionice idle). 100 chunks x 512 = 51,200 tokens.
nice -n 15 ionice -c3 llama-imatrix -m ...-BF16.gguf -f calib/calib.txt -o imatrix.gguf --chunks 100 -c 512 -b 2048 -ub 512 -ngl 0 -t 6
# quantize (v2a; v2b = same without --imatrix). Positional type IQ4_NL is only the default; every group is overridden.
TT="--tensor-type ffn_(up|down)_exps=iq4_nl --tensor-type ssm_(in|out)=q8_0 --tensor-type attn_(q|k|v|output)=q8_0 --tensor-type ffn_(up|down)_shexp=q8_0 --token-embedding-type q8_0 --output-tensor-type q8_0"
llama-quantize --imatrix imatrix.gguf $TT ...-BF16.gguf v2a-IQ4NL-imat.gguf IQ4_NL 6
llama-quantize $TT ...-BF16.gguf v2b-IQ4NL-noimat.gguf IQ4_NL 6
# KLD: base logits once, then each quant (wiki.test.raw, 40 chunks x 512)
llama-perplexity -m ...-BF16.gguf -f wiki.test.raw -c 512 --chunks 40 -ngl 0 -t 6 --kl-divergence-base base.kld
llama-perplexity -m <quant>      -f wiki.test.raw -c 512 --chunks 40 -ngl 0 -t 6 --kl-divergence-base base.kld --kl-divergence
```
`--tensor-type` takes a regex on the tensor name; `--dry-run` confirmed the map before the real run (18,015 MiB = 4.79 bpw predicted; the file is 17.60 GiB with metadata). The whole run is scripted in `pipeline.sh` / `p2.sh`; raw output in `logs/`.

## Timings (wall clock, 6 threads, nice/ionice idle, contended)
| step | time |
|---|---|
| imatrix, 100 chunks, BF16 | **16,564 s (4 h 36 min)** |
| quantize v2a / v2b | 226 s / 206 s |
| BF16 base logits, 40 chunks | 5,622 s (94 min) |
| KLD run: v1 / v2a / v2b / JLuethe | 743 s / 521 s / 650 s / 413 s |

The imatrix took more than twice the "couple of hours" we aimed for. The 63 GB BF16 does not fit in the 39 GB of page cache that was free (a Strata server and the upload were running), so every pass re-read the file from disk (about 300 MB/s, ~50 % iowait). First passes ran in 100 s; later ones in 8 to 16 min. Q8_0 for the imatrix would have fit in cache and been much faster; we kept BF16 as specified.

## Sanity check (CPU, chat template via llama-cli `-st --reasoning-format none`)
Prompt `Explain in two sentences why the sky is blue.` on v2a: the template applies, the reply opens with `<think>` and reasons coherently about Rayleigh scattering (200-token cap, `logs/smoke-v2a-raw.txt`). Speed on the 8-core CPU while other jobs ran: prompt about 26 t/s, generation about 8.5 t/s, the same as JLuethe's Q4_0 file (8.6 t/s), so IQ4_NL is not slower than Q4_0 here. One earlier run showed 4.0 t/s generation; that was under heavier contention. These are noisy and not a speed benchmark. Not tested: long context, tool calls, GPU, real task scoring.

## What we are unsure about
- **KLD is not task quality.** One text domain (wikitext test), 40 x 512 = 20k tokens. We did not run the harness tasks on v2a. The calibration text is mostly our workload, but KLD is measured on wikitext, so it cannot show an imatrix benefit on our own tasks.
- Why the imatrix did nothing for KLD: possibly because IQ4_NL is already good, because 100 chunks over 128 experts is thin (about 2.4k tokens per expert on average, less for rarely routed ones), because special tokens were not parsed, or because the calibration mix is off. We did not test which.
- The tensor-type regexes were checked with `--dry-run` and by dumping the output headers, but we did not try other splits (for example Q6_K-like precision for `ffn_down_exps` only, or IQ4_XS where it fits).
- Same-top and KLD standard errors treat tokens as independent; chunks are correlated, so the true errors are probably somewhat larger.
- v2a vs v2b ordering on KLD is a tie within error; do not read "v2b p99 is lower" as meaningful.

## What didn't work / went wrong
- The `llama-imatrix` binary was not in the v1 CPU build; built it with `cmake --build build --target llama-imatrix`.
- First calibration build was 649 KB with workload text swamping the mix (long model replies); capped items at 3,500 chars and rebuilt (362 KB).
- `ionice -c3` plus the cache thrash made the imatrix slow (see Timings). It was run to completion, not cut short.
- Foreground tool calls are cut at 120 s here, so everything long ran as a detached script.
