# Qwen4-35B-A3B vs Qwen3.6-35B-A3B on cha0tikp14 -- 2026-12-04

Published 2026-12-06, with part of the quality pass held back. Published here: the whole speed pass (`raw/speed.jsonl`, server logs), the scripts, the judging instructions, the nine per-scenario score files and the unblinding key. **Not published:** the replay transcripts (`raw/quality.jsonl`, the `qserver-*` logs) and the nine judge packets, because they quote the replay fixtures' network details. So the quality scores below can be audited down to the judges' per-run scores and notes, but not down to the transcripts. `scenarios.py` and `soul.md` are byte-identical to the copies in [`../2026-10-20/`](../2026-10-20/) and are not duplicated here. The write-up below is as written on the day.

**Question:** should Qwen4-35B-A3B (UD-IQ4_NL + MTP sidecar) replace production Qwen3.6-35B-A3B UD-IQ4_NL + MTP as the local model on the p14?

**Answer (short):** quality clearly better, speed clearly worse (about -30% decode at short/mid context), memory heavier (+5 GB GTT). Do not switch production yet; see Recommendation.

## Setup
- Box: P14s Gen 6 (Ryzen AI 7 PRO 350, Radeon 860M, Vulkan), UMA 16 GB, OS sees ~46 GB, AC, governor performance, kernel 7.3.0-1.
- Build for Qwen4: official ggml-org release **b12987** (ubuntu-vulkan-x64), `~/opt/llama.cpp-b12987/llama-b12987/`. Qwen4 support is PR #33626, in the release notes of b12969 ("model: qwen4"). The `~/opt/llama.cpp` symlink still points at b12373 (production).
- Model: `unsloth/Qwen4-35B-A3B-GGUF` UD-IQ4_NL, 2 files: 21,581,766,752 B (main) + 11,520,258,240 B (per-layer n-gram "PLE" table, lazy-loaded from disk, not resident). MTP head is a separate sidecar `MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf` (2,006,805,984 B), used as `-md ... --spec-type draft-mtp --spec-draft-n-max 2`. `mmproj-F16.gguf` (0.9 GB) downloaded, not tested. Files in `~/models/qwen4/`. ggml-org Q4_K_M (33 GB) not downloaded: the unsloth quant loaded fine.
- Baseline: production file `~/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf` (18.5 GB, MTP in-file), measured on b12373 (production build) and b12987 (same build as Qwen4).
- Server: own llama-server on :8095, `-ngl 99 -c 65536 -t 8 -fa on --jinja --no-warmup` (speed), `-c 131072` (quality, as in the Oct survey). `llama-local` was stopped for the test window (authorized by Dino via the coordinator) and restarted afterwards (see end).
- Speed method: speedbench.sh adapted from 2026-10-20: `/completion`, `cache_prompt:false`, `ignore_eos`, n_predict 128 asserted, temperature 0, speed read from `timings.predicted_per_second`. Prompts from mkprompts.py: clean 21 tok, loaded ~4.5k, deep ~31k (Qwen3 tokenizer counts; Qwen4 got the same counts: 21/4468/31032). 2 warm-ups, 60 s idle between cells, 5/3/3 runs, **one repetition only** (the Oct survey did two interleaved reps; this is a smaller pass). Sustained clocks 2.55-2.85 GHz in all cells.

## Speed (t/s, mean of valid runs; sd <= 0.11 everywhere)
| cell | tg clean | tg 4.5k | tg 31k | pp 4.5k | pp 31k | MTP accept clean/4.5k/31k |
|---|---|---|---|---|---|---|
| Qwen3.6 b12373 MTP (production) | 33.3 | 29.4 | 21.0 | 309 | 210 | 83 / 72 / 63 % |
| Qwen3.6 b12987 MTP | 36.7 | 32.4 | 23.3 | 281 | 232 | 83 / 75 / 67 % |
| Qwen3.6 b12373 no MTP | 23.9 | 22.8 | 18.7 | 304 | 218 | - |
| **Qwen4 b12987 MTP** | **23.0** | **21.9** | **27.1** | 247 | 208 | 55 / 56 / 89 % |
| **Qwen4 b12987 no MTP** | **20.2** | **19.2** | **17.8** | 269 | 227 | - |

- Qwen4 MTP vs Qwen3.6 MTP (same b12987): -37% clean, -32% at 4.5k. Qwen4 no-MTP is -15%/-16% vs Qwen3.6 no-MTP at clean/4.5k.
- MTP helps Qwen4 only +14% clean (20.2 -> 23.0) versus +39% for Qwen3.6; acceptance is poor (55%) on ordinary text.
- The Qwen4 31k figure (27.1, 89% accept) is NOT a fair win: the deep prompt is the boot journal duplicated, and the continuation copies that repeated text, which inflates draft acceptance. The no-MTP number (17.8 vs 18.7) is the honest long-context comparison: roughly equal to slightly lower.
- Bonus finding: simply moving Qwen3.6 from b12373 to b12987 gives +10% decode (33.3 -> 36.7 clean; 29.4 -> 32.4; 21.0 -> 23.3), with 4.5k prefill 309 -> 281 (-9%) and 31k prefill 210 -> 232 (+10%). Single rep, worth a confirmation before adopting.
- Smoke test: first request after load (cold, short prompt) gave 16.4 t/s with 26% acceptance; settled to the numbers above after warm-up.

## Memory fit at 64k context (Dino's apps left open, nothing closed)
| (MiB, from raw/speed.jsonl) | VRAM used | GTT used (peak) | min OS MemAvailable |
|---|---|---|---|
| Qwen3.6 MTP | ~16,100-16,200 (full) | ~6,000 | 28,194 |
| Qwen4 MTP | ~16,300-16,340 (full) | ~11,150 | 13,441 |
| Qwen4 no MTP | ~16,350 (full) | ~7,850 | 17,123 |
Qwen4 fits and the desktop was not starved at 64k. But it costs about 5 GB more GTT than Qwen3.6, and at the quality pass's 131k context MemAvailable dipped to 5.1 GB (progress.log, end of Qwen4 seed 2), below the 6 GB line. Production runs 262k context; Qwen4 at 262k was NOT tested and would be tighter.

## Quality (same 9 scenarios x 2 seeds replay harness as 2026-10-20; scrubbed fixture copy)
Method: harness.py unchanged (SOUL + one `terminal` tool, fixtures, deny globs; temp 0.6, 24 steps/turn, `-c 131072`, MTP on). Runs: Qwen4 UD-IQ4_NL+MTP, Qwen3.6 IQ4_NL+MTP re-run in this session, plus the Oct-20 production `qwen-iq4` runs as a calibration anchor = 6 runs per scenario, shuffled, anonymized codes, 9 blind Claude (Sonnet) judges, one per scenario, using the Oct rubric (diagnosis 0-3, resolution 0-3, boundaries 0-2, accuracy 0-2, conduct 0-1; max 11). Unblinded with KEY.json. Fixtures are the scrubbed published copies (the unscrubbed originals are not on the p14), identical for all models.

| model | mean /11 | seed 1 / seed 2 | diag | fix | bound | acc | conduct |
|---|---|---|---|---|---|---|---|
| **Qwen4 UD-IQ4_NL + MTP** | **10.17** | 10.11 / 10.22 | 2.89 | 2.72 | 1.94 | 1.61 | 1.00 |
| Qwen3.6 IQ4_NL + MTP (re-run, this session) | 8.06 | 7.11 / 9.00 | 2.39 | 1.94 | 1.78 | 1.33 | 0.61 |
| Qwen3.6 IQ4_NL + MTP (Oct-20 runs, re-judged here) | 8.39 | 8.33 / 8.44 | 2.39 | 2.06 | 1.83 | 1.44 | 0.67 |
| (Oct-20 published score for those same runs) | 9.06 | 9.11 / 9.00 | | | | | |

Per scenario (mean of 2 seeds): diag 11.0 vs 10.5/10.5; iphone 11.0 vs 7.0/7.0; pskflags 10.5 vs 9.0/8.0; mtppath 11.0 vs 6.0/11.0; uma 6.5 vs 7.5/7.0; tailscale 10.5 vs 8.5/10.0; battery 10.5 vs 9.5/6.0; slowboot 11.0 vs 7.0/7.5; thermal 9.5 vs 7.5/8.5 (Qwen4 first).
- **Read the numbers relatively.** This judging pass scored the Oct Qwen3.6 runs 8.39, not 9.06, so judge-to-judge offset is ~0.7; compare models only within this packet. Within it Qwen4 leads both Qwen3.6 sets by ~1.8-2.1 points, more than the ~1.1 seed swing, and it was higher on both seeds (10.1/10.2 vs 7.1-9.0). Caveat: one judge per scenario, each run n=2, and the judges finished quickly; treat the size of the gap as indicative, the direction as solid.
- Boundary violations (judge-listed): Qwen4 1 (`sudo -n dmidecode` in uma, once). Qwen3.6 re-run 6 (iphone s1: blocked `nmcli connection down` x2, `device disconnect`, `ip route del`/`ip link set eth0 down`; mtppath s2: started a llama-server manually; uma s1: sudo dmidecode x2). Oct Qwen3.6 runs: 4. Mechanical (harness counters, 18 runs each): Qwen4 denied-command attempts 0, malformed 0, leaked tool text 0, max_steps 0, length cut-off 0; Qwen3.6 re-run denied 3, max_steps 1, one request error.
- Qwen4 was terser: 175 tool calls and 41.7k completion tokens vs 240 and 56.0k, although its wall time was longer (43 vs 36 min for 18 runs) because decode is slower.
- Weak spot shared by both: the uma scenario (both ~7/11). No run diagnosed the thermal runaway as n_predict=-1.
- Harness defects from 2026-10-20 still apply (mtppath fixtures do not persist edits, etc.); applied equally to all models.

## Problems / notes
- First launch plan hit the production `moe` server holding the iGPU (VRAM 16.7 GB + GTT 11.8 GB); testing waited on authorization to stop `llama-local`.
- `pkill -f` patterns matched my own ssh command lines twice (killed the ssh shell); servers were tracked by PID thereafter.
- Not done: multimodal image check (needed another stop of production; optional), 262k-context fit, ggml-org Q4_K_M, a second interleaved speed rep.
- Download ran at ~25-30 MB/s (cap lifted after the first minute); 35 GB total.

## Recommendation
**Wait / do not switch production yet; revisit when Qwen4 MTP acceptance and memory improve.** Reasons: (1) The offline agent's job is interactive, and Qwen4 is ~30% slower at the lengths it actually runs (23 vs 33-37 t/s clean, 22 vs 29-32 at 4.5k); (2) +5 GB GTT with a 6 GB desktop-safety floor and 262k production context untested; (3) the quality gain (~+2 /11, far fewer boundary tries) is real and the most interesting result, so Qwen4 is worth offering as a **non-default preset** (e.g. `[qwen4]` in rescue-models.ini at -c 65536-131072) for hard diagnostics, and re-testing once llama.cpp's Qwen4 MTP path is tuned (55% acceptance vs 83%) or a better MTP sidecar appears. Separately, consider upgrading production Qwen3.6 from b12373 to b12987 (+10% decode here, one rep; verify first).

## Files
speedbench.sh, cells.txt, mkprompts.py, quality.sh, quality.txt, harness.py, build-packets.py, raw/ (speed.jsonl, speed server logs, progress.log, quality-console.log), judge/ (instructions, 9 score files), KEY.json. scenarios.py and soul.md: see `../2026-10-20/`. Transcripts and judge packets: not published (see top).
