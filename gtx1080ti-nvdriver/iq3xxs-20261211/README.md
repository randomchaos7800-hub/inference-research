# Qwen4-35B-A3B GSQ-RCO IQ3_XXS on two GTX 1080 Ti: speed, fidelity, a 20-task A/B, and Strata PR #8738 -- 2026-12-11

**Question:** ISTA-DASLab's GSQ-RCO IQ3_XXS quant of Qwen4-35B-A3B (14.47 GiB) is about 1/3 smaller than the Unsloth UD-IQ4_NL the bench serves. Its model card says it keeps 100.2% of the base model's benchmark accuracy. On two 1080 Tis: does it load on each engine, how fast is it, how far does it drift from the reference, and should it replace production?

**Answer (short):**
- **Do not replace production UD-IQ4_NL.** IQ3_XXS has **2.7-3.5x the KL divergence** of UD-IQ4_NL against a Q8_0 reference (wiki 0.1568 vs 0.0573; code 0.1569 vs 0.0442). On production's one-card Strata setup it is only +14% / +3% faster on decode and slower on prefill (680 vs 890 tok/s at 4.4K).
- **The one big speed win is Chinook on two cards:** 127.4 / 113.7 tok/s (reasoning / code prompt) on IQ3_XXS against 54.7 / 44.4 on UD-IQ4_NL, because IQ3_XXS fits resident in 7.8 GiB per card while UD-IQ4_NL spills.
- **On a 20-task practical A/B the two quants tied** (59 of 60 each over three rounds); the tasks were too easy to separate them. That is no evidence of a quality difference either way, not evidence of parity.
- Neither Strata nor Chinook could run the file at the start of the day; we added native kernels for both (local branches, patches here).
- **Strata PR #8738** (int8 prefill kernels for i-quant expert downs, by another contributor) raised fresh prefill on this file by **+24.7% to +27.9%** on our cards with decode unchanged; posted on the PR.
- The card-0 path degraded mid-afternoon and the bench was rebooted once (details under What broke).

## Box and setup
- 2x GTX 1080 Ti (PCIe 3.0 x8/x8), i7-9700K, 46 GB RAM, nvdriver production build, NVIDIA 580.178.04 userspace, CUDA 12.9.
- Model: ISTA-DASLab Qwen4-35B-A3B GSQ-RCO IQ3_XXS (and IQ3_S for fidelity), against Unsloth UD-IQ4_NL; Q8_0 as the fidelity reference.
- Engines: llama.cpp a105b19; Strata (production v0.2.28 base, plus our `iq3xxs-native` branch); Chinook v0.9.4 (plus our `iq3xxs-native` branch).
- Speed method: LocalMaxxing's two canonical prompts, 32K context, temperature 0, dry-run only (nothing uploaded), as in [../chinook-localmaxxing-20261210/METHOD.md](../chinook-localmaxxing-20261210/METHOD.md). Per-row command lines in [cmds/](cmds/), driver script [rows.sh](rows.sh), logs [logs/batch*.out](logs/).

## Engine support on sm_61 (before -> after our code)
| Engine | Before | After |
|---|---|---|
| llama.cpp a105b19 | native | native |
| Strata | refused at load (no GPU kernels for IQ2_XXS / IQ2_XS / IQ2_S expert downs) | native: one line adding formats 16, 17, 22 to `STRATA_D_FMTS`; dequant bit-exact vs ggml ([patches/strata/](patches/strata/), [logs/strata-parity.log](logs/strata-parity.log)) |
| Chinook v0.9.4 | converted 10 down layers to Q8_0 at load | native for 4 down formats (about +1.7k lines, 6 commits); parity bit-exact dequant, down-kernel error at most 2.7e-7 ([patches/chinook/](patches/chinook/), [logs/chinook-parity-card*.log](logs/)). IQ1_M gate/up still converted. |

Nothing was pushed upstream. Strata PR #8738 (below) turned out to cover the Strata side on its newer base.

## Speed (decode tok/s, reasoning-v1 / code-v1; [speed-table.txt](speed-table.txt), per-run LocalMaxxing CLI output in [lmx-runs/](lmx-runs/))
| Engine | Model | Cards | MTP | Decode | Peak VRAM GB | Notes |
|---|---|---|---|---|---:|---|
| Chinook | UD-IQ4_NL | 2 | on | 54.7 / 44.4 | 20.54 | spills to host |
| Chinook | IQ3_XXS | 2 | on | **127.4 / 113.7** | 20.54 | 7.8 GiB per card, resident |
| Chinook | IQ3_XXS | 2 | off | 95.5 / 95.6 | 19.68 | |
| Chinook | IQ3_XXS | 1 | on | 57.5 / 52.9 | 10.27 | spills |
| llama.cpp | UD-IQ4_NL | 2 | off | 56.6 / 55.6 | 20.81 | |
| llama.cpp | IQ3_XXS | 2 | off | 54.5 / 53.3 | 14.6 | |
| llama.cpp | IQ3_XXS | 2 | on | 88.0 / 66.9 | 15.34 | |
| Strata | UD-IQ4_NL | 2 | on | 92.1 / 82.0 | 20.47 | |
| Strata | IQ3_XXS | 2 | on | 97.9 / 79.8 | 18.59 | resident |
| Strata | UD-IQ4_NL | 1 (production setup) | on | 78.4 / 72.1 | 10.39 | 84% expert-cache hit |
| Strata | IQ3_XXS | 1 | on | 89.1 / 74.3 | 10.39 | 94% expert-cache hit |

Prefill at 4.4K tokens ([long/](long/)): Strata 680 (IQ3_XXS) vs 890 (UD-IQ4_NL); llama.cpp 1300 vs 1470. Single session per row.

## Fidelity against Q8_0 (llama.cpp `llama-perplexity --kl-divergence`, 64 x 512 tokens; [logs/kld-summary.txt](logs/kld-summary.txt))
| Model | Wiki PPL | Wiki KLD | Code KLD | Code same-top-p |
|---|---:|---:|---:|---:|
| UD-IQ4_NL | 7.177 | 0.0573 | 0.0442 | 95.8% |
| IQ3_S | 7.272 | 0.1240 | 0.1256 | 93.3% |
| IQ3_XXS | 7.311 | 0.1568 | 0.1569 | 92.5% |

Reference Q8_0 wiki PPL 7.1377. The model card's "100.2%" is end-task benchmark accuracy, which we did not rerun; KLD measures how far each token's distribution moves, a different thing.

## 20-task A/B, one card, Strata (run overnight 12-11/12; [task-ab/](task-ab/))
- 20 tasks: 7 code with hidden tests, 7 math with exact integer answers, 6 "needle" summaries with 1.5K-12K-token prompts each hiding one or two invented facts ([mk_tasks.py](task-ab/mk_tasks.py), [tasks.json](task-ab/tasks.json), scorer [score.py](task-ab/score.py), runner [e3_run.py](task-ab/e3_run.py)).
- Production's Strata v0.2.28 binary cannot load the IQ3_XXS file, so **both arms used the PR #8738 base build** (`7f7dda380`), card 1 only, 32K context, int8 KV, MTP on, temperature 0, seed 1, thinking off. Three interleaved rounds per model, fresh server each.

| Model | Round 1 | Round 2 | Round 3 | Total of 60 | Code | Math | Needle |
|---|---:|---:|---:|---:|---|---|---|
| UD-IQ4_NL | 20 | 19 | 20 | 59 | 21/21 | 20/21 | 18/18 |
| IQ3_XXS | 20 | 19 | 20 | 59 | 21/21 | 20/21 | 18/18 |

Per-task differences: digit sum IQ4 3/3, IQ3 2/3; modular power IQ4 2/3, IQ3 3/3. Pooled from the task runs (not a controlled speed test): decode median 79.7 (IQ4_NL) vs 86.1 (IQ3_XXS); prefill on the needle prompts 875 vs 604 ([scores-final.json](task-ab/scores-final.json)). Full write-up: [../strata-ep2-determinism-20261211/report-overnight.md](../strata-ep2-determinism-20261211/report-overnight.md), "Experiment 3".

## Strata PR #8738 on our cards ([strata-pr8738/](strata-pr8738/))
[PR #8738](https://github.com/Niko1221/Strata/pull/8738) adds int8 prefill kernels for i-quant expert down projections; its author measured +28.8% to +37.7% prefill on dual TITAN Xp. We ran base `7f7dda380` (A) against the PR `2ea93e7db` (B), three interleaved rounds, 1 and 2 cards. Full results and every run: [strata-pr8738/README.md](strata-pr8738/README.md).

| Cards | Metric | A: base | B: PR | B vs A |
|---|---|---:|---:|---:|
| 1 | prefill 4.4K | 677.9 | 845.3 | **+24.7%** |
| 1 | prefill ~17K | 733.3 | 924.2 | **+26.0%** |
| 2 | prefill 4.4K | 695.2 | 889.2 | **+27.9%** |
| 2 | prefill ~17K | 1084.0 | 1365.1 | **+25.9%** |
| 1 / 2 | decode | 89.6 / 99.3 (reasoning) | 90.8 / 98.2 | within ±2% (noise) |

- The PR's own parity test passes on the 1080 Ti (115 checks, all ok) and `native_expert_down_ref_test` shows 0 failures; the int8 path covers 40 of 40 layers.
- Greedy output: identical on short prompts; different (equally correct) wording on 4.4K and 17K prompts, and B differed between two sessions at 17K. Needle recall 6/6 on both.
- Our one-line Strata decode change is not needed on the PR's newer base: it already lists those formats.
- Posted: <https://github.com/Niko1221/Strata/pull/8738#issuecomment-7643408310>.

## What broke
- **Card 0 degraded after about 14:36:** two-card launches failed with "busy" and driver notes `53430001 dead0002/dead0004`. The bench was rebooted at 15:35; afterwards the two-card CUDA check and cross-card copy passed and production came back. Cause not found. Rows lost to it and to load failures: Chinook IQ3_S, Strata IQ3_XXS without MTP ([lmx-runs/failed.tsv](lmx-runs/failed.tsv)).
- Load failures logged in [lmx-runs/failed.tsv](lmx-runs/failed.tsv): Strata IQ3_XXS 2-card once at 13:59 (it then ran at 14:00), Strata IQ3_XXS 2-card without MTP three times, Chinook IQ3_S once. Causes were not recorded.

## Public posts
- X thread, 12-11: <https://x.com/cha0tik/status/2131550733858431298>
- The 20-task result is the "59/60 smaller quant" in the 12-12 reply <https://x.com/cha0tik/status/2131808845882372240>.

## Files
- [report.md](report.md) -- the coordinator's report as saved that afternoon
- [speed-table.txt](speed-table.txt), `lmx-runs/` (per row: summary, hardware, CLI logs, dry-run verdicts; payload bodies left out), `long/` (4.4K prefill runs and plan lines), `cmds/` (server command per row), `logs/` (KLD, parity, batch logs)
- `patches/` -- our native-kernel branches for Strata and Chinook as patch files (author emails removed)
- `task-ab/` -- the 20-task set, scorer, runner and scores
- `strata-pr8738/` -- PR #8738 test: write-up (draft comment cut), raw outputs, parity test output
