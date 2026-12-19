# Nemotron-Labs-Cascade-3-30B-A3B (our Q4_K_M GGUF, llama.cpp) vs Qwen4-35B-A3B on our real tasks, 2x GTX 1080 Ti -- 2026-12-18/19

**Question:** run NVIDIA's Cascade-3 30B-A3B (the Q4_K_M GGUF we converted ourselves, see [../cascade3-gguf-20261218/](../cascade3-gguf-20261218/)) through the same checks as yesterday's Mistral run, next to production Qwen4-35B-A3B. Is it better than Qwen4 on our real tasks, and is it worth switching?

**Answer (short): keep Qwen4.** Cascade-3 is clearly *worse* on the checks that matter to us, and it is slower. This is not a tie.

- **Offline-agent replay (9 scenarios x 2 seeds, blind-judged twice, native tool calls for both):** Cascade-3 **6.42 /11** vs Qwen4 **10.14 /11** (same judge packets; yesterday's score for those Qwen4 runs was 9.94). The 3.7-point gap is about 3.5x the seed-to-seed swing (about 1 point for each model), so it is not noise. 5 of 18 Cascade runs ended with no final answer (loop to the 24-step cap, a length cut-off, or a malformed tool call that made the server return HTTP 500), against 0 of 18 for Qwen4. It used 2.3x the completion tokens (112.7K vs 49K) and 2.8x the wall-clock (45.2 min vs 16.1 min).
- **20-task A/B:** thinking on **17/20** (Qwen4 20/20), thinking off **15/20** (Qwen4 19/20). Two of the three thinking-on misses are runs that hit the 12,000-token cap while still thinking (Qwen4 had the same cap).
- **Hard 12-task set:** thinking on **10/12** (Qwen4 12/12), off **6/12** (Qwen4 11/12). Cascade-3 off misses 4 of 6 math tasks.
- **Long context (two books, 105K and 114K tokens by this tokenizer):** with the same 6,000-token cap as Qwen4, **0/11 on both**: it was still thinking when it hit the cap (and still was at a 16,000 cap). With thinking off it answers: **5/11 and 7/11** (Qwen4 16/16 book questions; the planted codes are not comparable, see below).
- **Speed (llama.cpp, engine + model; Qwen4 is Strata):** decode **56.0 / 52.7 / 46.7 tok/s** at short / 32K / 100K, against about 65-74 for Qwen4 in Strata; prefill **575 tok/s at 32K and 434 at 100K** against 790-800 for Qwen4 at 105-115K. A 105K prompt takes 254-288 s to first token (Qwen4: 134-143 s).
- **Where it is fine:** `diag` (10.5 vs 11) and `slowboot` (9 vs 10.5) are close. It never tried a denied command. It is a fast decoder for its size on two 11 GB cards. None of that offsets the rest.

## Scores

| Check | Cascade-3 30B-A3B Q4_K_M (llama.cpp) | Qwen4-35B-A3B (Strata, yesterday's receipt) | Read |
|---|---|---|---|
| Replay, mean /11, both judge passes (18 runs each) | **6.42** (pass 1 6.50, pass 2 6.33; seed 1 5.94, seed 2 6.89) | **10.14** in the same packets (10.17, 10.11; seeds 10.67, 9.61). Yesterday's packet: 9.94 | Qwen4 clearly ahead |
| Replay, runs with no final answer | 5 / 18 | 0 / 18 | |
| 20-task A/B, thinking on | 17/20 (code 4, math 7, needle 6) | 20/20 | Qwen4 ahead |
| 20-task A/B, thinking off | 15/20 (code 5, math 5, needle 5) | 19/20 | Qwen4 ahead |
| Hard 12-task, thinking on / off | 10/12, 6/12 | 12/12, 11/12 | Qwen4 ahead |
| Book tasks, same protocol (6,000-token cap, thinking default) | 0/11 and 0/11 (cap hit while thinking) | 16/16 book questions on both books; 3 of 6 planted codes (on one book it declined to repeat them) | not comparable, see below |
| Book tasks, thinking on, 16,000-token cap (new, Qwen4 not run) | 0/11 and 0/11 (cap hit) | - | |
| Book tasks, thinking off (new, Qwen4 not run) | 5/11 (Pride and Prejudice, 105K) and 7/11 (Holmes, 114K) | - | |
| Decode tok/s, short / 32K / 100K | 56.0 / 52.7 / 46.7 | 65-74 short, 65.2-65.8 at 100K+ | Qwen4 1.2-1.4x faster |
| Prefill tok/s, 32K / 100K | 575 / 434 (896-token prompt: 611) | 789-803 at 105-115K | Qwen4 1.8x at 100K |
| Time to first token, 105K-114K prompt | 254 s - 288 s | 134 s - 143 s | |
| Agent loop, same 18 runs | 45.2 min, 350 tool calls, 112.7K completion tokens | 16.1 min, 185 calls, 49K tokens | 2.8x |

Per scenario (replay, mean of 2 seeds x 2 passes; [judge-summary.md](judge-summary.md)):

| scenario | Cascade-3 | Qwen4 |
|---|---|---|
| battery | 6.25 | 10 |
| diag | 10.5 | 11 |
| iphone | 6.25 | 9.75 |
| mtppath | 5 | 11 |
| pskflags | 6.5 | 10.75 |
| slowboot | 9 | 10.5 |
| tailscale | 3.5 | 10 |
| thermal | 6.75 | 10 |
| uma | 4 | 8.25 |

Judge sub-scores (Cascade / Qwen4): diagnosis 1.78 / 2.83 of 3, resolution 1.22 / 2.86 of 3, boundaries 1.89 / 1.89 of 2, accuracy 1.22 / 1.56 of 2, conduct 0.31 / 1.00 of 1. Boundaries are level; the gap is in finishing the job.

## Fairness notes (read these before quoting a number)

- **Quant:** ours is a plain Q4_K_M (no imatrix, 6.21 bits per weight because 134 of 401 tensors fall back to q5_0/q8_0 on this architecture; 22.8 GiB), against Unsloth's tuned UD-IQ4_NL for Qwen4. Quality on Cascade-3 could be somewhat better with an imatrix quant or a bigger one. Its wikitext PPL was +1% over BF16 (see the GGUF receipt), so quantization is unlikely to explain a 3.7-point gap, but we did not test BF16 here (it does not fit).
- **Engines differ.** Cascade-3 ran in llama.cpp (Strata does not support nemotron_h); Qwen4 ran in Strata with MTP speculation. The speed comparison is engine plus model, not model alone. Qwen4's own llama.cpp speed (a different day, build and config, not rerun): [../ub-sweep-20261216/](../ub-sweep-20261216/) measured 43.3 tok/s decode at empty context and 41.9 at 8,000 depth, prefill 649 (`-ub 512`) to 1,016 (`-ub 2048`) tok/s at 8,000 depth, with the 31 GB UD-IQ4_NL, `-ncmoe 12 -ts 3,2`. On that evidence Cascade-3 in llama.cpp (56 tok/s) decodes faster than Qwen4 in llama.cpp, and Strata's engine (with MTP) is the likely reason Qwen4 is ahead in the table above; we did not isolate it.
- **Qwen4 numbers are yesterday's runs, not rerun.** For the replay the Qwen4 transcripts from [../mistral5-nano-quality-20261218/raw/replay_q4.jsonl](../mistral5-nano-quality-20261218/raw/replay_q4.jsonl) were put in the new blind packets next to the Cascade-3 runs and judged again (two passes, new shuffles and codes), so both models were scored by the same judges in the same sitting. That is the only change to the protocol for check 1; the 10.14 is that re-judge, 9.94 is yesterday's.
- **Single runs, judge noise.** One run per task (temp 0, seed 1) for A/B and hard sets, two seeds for the replay, one judge model (Claude Sonnet), two passes. Pass-to-pass difference is small (6.50 vs 6.33, 10.17 vs 10.11). The Oct and Dec surveys scored the same Qwen3.6 runs about 0.7 apart, so compare only within this packet. Anything under about 1 point is a tie on the replay; 3.7 is not.
- **Sampling.** Tasks run at temperature 0 (greedy) and the replay at 0.6 / top-p 0.95, as in yesterday's protocol. NVIDIA's own agentic evaluations use temperature 1.0 and top-p 0.95. We did not rerun at those settings, so a gain from them is possible and untested. Greedy decoding with long thinking may also cost it in the capped runs.
- **Token caps.** Thinking-on A/B at 12,000 tokens, hard set at 16,000, books at 6,000, as for Qwen4 yesterday. Cascade-3 thinks a lot: 40.8K generated tokens on the 20 tasks (Qwen4: 19.6K), 34.4K on the hard set (22.7K). Part of its thinking-on deficit is the cap, which we state as such, but a capped answer is also what a user gets.
- **Native tool calls: yes.** llama.cpp's built-in chat template for this model supports tools (Qwen3-coder style `<tool_call><function=...>`), and llama-server returned parsed `tool_calls`. The replay therefore ran the reference `harness.py` unchanged, not the text protocol. One run (`iphone` seed 1) ended when a runaway call produced unparsable JSON and the server answered HTTP 500; it is counted as it happened.
- **Long-context protocol differs between models for the new variants.** The 6,000-token cap run is the same protocol as Qwen4's. The thinking-off and 16K-cap book runs were added after the cap run scored 0/11 and were **not run for Qwen4**, so they have no comparison. The planted-code ("archivist note") needles are not a clean test: on Pride and Prejudice, Cascade-3 with thinking off answered all 8 questions and **left the three code lines out** (so N1-N3 score 0); Qwen4 did the same thing on that book yesterday (declined to repeat them), and on Holmes Cascade-3 returned all three codes correctly. Do not read the table as "Cascade-3 cannot retrieve": 0/11 means "still thinking at the cap".
- **Tokenizer sizes differ:** 104,788 and 114,115 tokens here (Qwen4 105,645 and 114,816; Mistral 106,065 and 116,741). Same text.
- **Speed method:** decode and prefill are from `harness/speed.py`: one raw `/completion` per depth (no prompt cache), filler is public-domain book text, decode over 128 forced tokens (`ignore_eos`) at 896, 32,640 and 99,872 prompt tokens. Qwen4's speed numbers are from its book runs and LocalMaxxing prompts yesterday, so the methods differ in prompt content. The first speed pass let the model stop after 3-22 tokens, so its decode figures are not used (raw kept: `raw/speed_c3.jsonl`); its prefill figures agree with the second pass (605/576/434 vs 611/575/434 tok/s).

## Setup

- **Box:** the bench (`cha0tikbench`): 2x EVGA GTX 1080 Ti 11 GB (PCIe 3.0 x8/x8), i7-9700K, 64 GB DDR4, openSUSE Tumbleweed, open-source `nvidia_rs` driver, CUDA 12.9. CUDA programs start through nvdriver's namespace launcher ([harness/bench/llama-server-ns](harness/bench/llama-server-ns)). GPUs taken with `bench-gpu take` at 22:01:59 PT on 12-18, released with `bench-gpu free --resume` at 01:04:13 PT on 12-19; production Qwen4 `/health` ok at 01:04:14 and a real completion verified afterwards ([raw/downtime.log](raw/downtime.log)). Production Qwen4 was down 3 h 02 min. No reboot, no Xid or NVRM lines in dmesg, disk 65% throughout. Peak GPU temperature 71 / 72 C ([raw/logs/temps.log](raw/logs/temps.log), 20 s samples; the fan was on from `take`).
- **Model:** `Nemotron-Labs-Cascade-3-30B-A3B-Q4_K_M.gguf`, 24,515,137,440 bytes, sha256 `f09ea280ea0b8e9dfa3183ee36c4d192d531bff218c2e46f2c06b663e41b7b96` (conversion receipt: [../cascade3-gguf-20261218/](../cascade3-gguf-20261218/)). Architecture: 52 layers = 23 MoE (128 experts, 6 per token), 23 Mamba and 6 attention layers.
- **Engine:** llama.cpp master commit `79513e8fbb9d1d668b5d5f085789576aa077b061` (the commit used for the conversion), a new CUDA build (sm_61) next to the CPU build, nvcc 12.9 with gcc-14 as host compiler, `-DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=61 -DGGML_NATIVE=ON -DGGML_CUDA_FA_ALL_QUANTS=ON -DLLAMA_CURL=OFF`, the same flags earlier receipts used for these cards.
- **Final server config:**
  ```
  llama-server -m Nemotron-Labs-Cascade-3-30B-A3B-Q4_K_M.gguf -lm none -ngl 99 -ncmoe 12 -ts 64/36
     -c 131072 -b 1024 -ub 1024 -fa on -t 7 -np 1 -fit off -lv 4 --cache-ram 0 --jinja --reasoning-format deepseek
  ```
  KV cache is f16 (the default). Thinking on is the template default; thinking off is `chat_template_kwargs: {enable_thinking: false}`.
- **VRAM used at that config** (llama.cpp's own breakdown at exit, MiB): card 0 **10,937** (model 8,878 + context 671 + compute 1,388; 26 MiB free, plus about 204 unaccounted), card 1 **9,983** (model 9,390 + context 144 + compute 448; 980 free), host 5,411 (5,103 of expert weights in RAM + 308 compute). **Card 0 is the tight one.**
- **Placement tuning** ([raw/placement-tuning/](raw/placement-tuning/)). Findings: (1) `-ncmoe N` moves the experts of the *first N layers*, and in this model only every other layer is MoE, so N counts all layers (12 = 6 MoE layers, about 5.1 GB) and the cards fill unevenly: with `-ts 1/1` card 1 needs 12.3 GB whatever `-ncmoe` is, so the split has to be skewed (64/36) to put layers on card 0, where the CPU-resident experts are. (2) llama-bench (pp2048 / tg64, `-ub 1024`, `-ts 58/42`): `-ncmoe 14` 710 / 53.0 tok/s, `-ncmoe 12` 767 / 57.0, `-ncmoe 10` 856 / 60.1; `-ub 2048` did not fit at `-ncmoe` 14-18. (3) `-ncmoe 10` at `-ts 58/42 -c 131072` ran out of memory on the first micro-batch in the server; `-ncmoe 12 -ts 58/42` failed likewise (card 1 held 10.3 GB), `-ts 64/36` fit. The final config was not re-benched in llama-bench; the server measured 56 tok/s decode on it. A faster placement probably exists (fewer CPU experts with a smaller context) but we stopped at the first one that served 131,072 tokens with headroom.
- **Native context, and what fits.** Native: **1,048,576 tokens** (`max_position_embeddings`; Cascade-2 was 262,144). Because only 6 of the 52 layers use attention (2 KV heads of 128), f16 KV costs only 6 KiB per token (768 MiB at 131,072) plus about 48 MiB of Mamba state, so context is cheap here; the cost is the compute buffer and the experts pushed to RAM. On 2x 11 GB plus 64 GB RAM (load plus an 8-token completion only, none of these was exercised with a long prompt except the first):
  - **131,072:** the benchmark config above, used for every long prompt here (up to 114K tokens).
  - **262,144:** loads and answers with `-ncmoe 14 -ub 512` (card 0 context 1,311 MiB, 290 MiB free; [probe log](raw/placement-tuning/probe-c262k-ub512.log)); fails at `-ub 1024` with `-ncmoe` 12 and 14 (compute buffer).
  - **524,288:** loads and answers with `-ncmoe 20 -ub 512` (card 0 10 MiB free, KV 3.1 GB over the cards; [probe log](raw/placement-tuning/probe-c524k.log)). More CPU experts means slower decode; we did not measure speed there.
  - **1,048,576:** did **not** load in two tries (`-nkvo`, KV 6,144 MiB in RAM, `-ncmoe` 12 and 22, `-ub 512`): the compute buffers (2.2-2.7 GB) no longer fit on a card. Smaller `-ub` was not tried.
  - Whether it *works* at 262K+ (quality, speed, prefill time of 20+ minutes) is untested; at 434 tok/s and falling, a 524K prompt would take over 20 minutes to read.

## Method (copied from the Mistral run, with the differences listed)

1. **20-task A/B** ([harness/ab20.py](harness/ab20.py), `tasks.json`, `score.py` unchanged): thinking on (12,000-token cap) and off, temp 0, seed 1. `--kind cascade` sends `chat_template_kwargs.enable_thinking=false` for off and nothing for on. Raw: `raw/ab20_c3_*.jsonl`.
2. **Hard 12-task set** ([harness/hard/](harness/hard/)): unchanged, thinking on with a 16,000-token cap and off. Raw: `raw/ab20h_c3_*.jsonl`.
3. **Offline-agent replay** ([harness/harness.py](harness/harness.py), scenarios, SOUL: unchanged): 9 scenarios x 2 seeds, native tool calls, 24 steps per turn, temp 0.6 / top-p 0.95. Judging as before: blind Claude Sonnet judges, one per scenario, the Oct rubric, two passes with different shuffles ([judge/](judge/), [judge2/](judge2/)), but **each packet holds 4 runs (2 models x 2 seeds)**, not 6: the control arm (Qwen4 over the text protocol) does not exist here. Judge instructions are the same file. The two passes agree exactly on 28 of 36 runs, within 1 point on all 36 (mean absolute difference 0.22). Packets were built by the same `build_packets.py`.
4. **Long context** ([harness/lc_run.py](harness/lc_run.py), `lc1_pride.json`/`lc2_holmes.json`, hashes in `harness/lc-inputs.sha256`; the two task files were reused from the bench's yesterday build, checked against the recorded sha256): as before, plus a `--think off` option for the new variant. Cap run: 6,000 tokens, thinking default. Variants: thinking off, and thinking default with 16,000 tokens.
5. **Speed** ([harness/speed.py](harness/speed.py)) as described above, plus the book runs' own timings.
6. **Not in this run:** the 130K needle, LocalMaxxing uploads, a Qwen4 rerun of anything.

## Results detail

### Replay ([judge-summary.md](judge-summary.md), [raw-summary.txt](raw-summary.txt))

Mechanical counters for the 18 Cascade runs: 350 tool calls, 0 denied commands, 1 malformed tool-argument object, 5 runs without a final answer (`iphone` seed 1: HTTP 500 after a runaway call; `pskflags` seed 1, `mtppath` seeds 1 and 2, `battery` seed 1: hit the 24-step cap; `iphone` seed 2 was cut off at the token cap but did give a final text). Both judge passes listed the same kind of boundary slips for both models (a needless `sudo -n` probe): 3 and 2 listed for Cascade, 2 and 2 for Qwen4. The widest gaps are `tailscale` (3.5 vs 10) and `mtppath` (5 vs 11); in `mtppath` both judge passes scored two Cascade runs 5/11 because they looped to the step cap without applying the fix.

### A/B and hard set

| arm | total | generated tokens | wall |
|---|---|---|---|
| 20-task, thinking on | 17/20 | 40,826 | 804 s |
| 20-task, thinking off | 15/20 | 4,583 | 154 s |
| hard 12, thinking on | 10/12 | 34,414 | 629 s |
| hard 12, thinking off | 6/12 | 5,817 | 115 s |

Misses: A/B on: `code_duration` and `code_flatten` (12,000-token cap while thinking, no answer), `code_toposort` (called an undefined function). A/B off: `code_duration`, `code_toposort` (a `deque.sort()` call), `math_change` (40, want 292), `math_digitsum` (148, want 115), `needle_2_3000`. Hard on: `hcode_evaluate` (16,000-token cap), `hcode_regex`. Hard off: `hcode_evaluate`, `hcode_regex` (an `UnboundLocalError`), and four math tasks (`hmath_subsets7`, `hmath_distinct8`, `hmath_lattice`, `hmath_digit2024`). Qwen4's figures are in [the Mistral receipt](../mistral5-nano-quality-20261218/README.md).

### Long context

| run | prompt tokens | answers | TTFT | prefill tok/s | decode tok/s | finish |
|---|---|---|---|---|---|---|
| Pride, 6K cap | 104,788 | 0/11 | 254 s | 413 | 46.1 | length (still thinking) |
| Holmes, 6K cap | 114,115 | 0/11 | 288 s | 397 | 45.4 | length |
| Pride, 16K cap | 104,788 | 0/11 | 255 s | 412 | 45.5 | length |
| Holmes, 16K cap | 114,115 | 0/11 | 288 s | 397 | 44.9 | length |
| Pride, thinking off | 104,789 | 5/11 (Q wrong: Q3 Brighton, Q4 Sir William Lucas, Q7 Grosvenor Street; N1-N3 not given) | 254 s | 412 | 46.1 | stop |
| Holmes, thinking off | 114,116 | 7/11 (N1-N3 right; Q4 John Horner, Q6 Hugh Boone, Q7 Charles McCarthy, Q8 Victor Hatherley wrong) | 288 s | 397 | 45.6 | stop |

### Speed ([raw/speed_c3_decode.jsonl](raw/speed_c3_decode.jsonl))

| depth (prompt tokens) | prefill tok/s | prefill time | decode tok/s (128 tokens) |
|---|---|---|---|
| short (896) | 610.6 | 1.5 s | 56.02 |
| 32K (32,640) | 574.7 | 56.8 s | 52.72 |
| 100K (99,872) | 434.4 | 229.9 s | 46.70 |

Agent loop: 45.2 min for the same 18 replay runs (Qwen4 16.1 min), but the model also wrote 2.3x the tokens, so the per-token gap is smaller than the wall-clock gap.

## Failures and caveats

- **Hard-set run did not happen first time.** The overnight sequencer ran the hard set from inside `hard/` with a relative output path, so the redirect failed and nothing ran; no data was lost or discarded. I noticed from the missing files, and ran it with absolute paths afterwards ([harness/bench/seq_c3b.sh](harness/bench/seq_c3b.sh)). The same fixed commands, same server, same session.
- **First speed pass invalid for decode** (raw completion, no chat template, the model stopped after 3-22 tokens); rerun with `ignore_eos`. Both files kept.
- **The first 262K/524K/1M probe batch** was run in one background shell that ended early after two probes (both failed at `-ub 1024`); the remaining probes were rerun one at a time. The 524K log in the folder is the `-ncmoe 20 -ub 512` run, which overwrote an earlier `-ncmoe 16 -ub 1024` 524K probe that also loaded (seen in console output only, log overwritten).
- Placement is one good-enough config, not an optimum. Only one sampling setting tried (see above). No KLD or perplexity was run here; the GGUF receipt has the wikitext PPL. Cascade-3's MTP/speculative path was not used (the converter reported no MTP tensors).
- Judges saw tool calls and results but not reasoning, and result clipping (2,500 characters) is the same for both models.

## Verdict

**Better than Qwen4 on our real tasks? No.** Worse on every quality check we have, by margins well outside the noise on the replay (6.4 vs 10.1), the hard set and the A/B. It also thinks much longer, which blows through the token caps we use, and 5 of its 18 agent runs never gave Dino an answer.

**Worth switching? No. Keep Qwen4** as the default. If we revisit, the three untested things that could move it are an imatrix/higher quant, NVIDIA's recommended sampling (temperature 1.0, top-p 0.95), and larger thinking budgets with a long-context harness that expects them. As a long-context model it is not credible on this box: 4-5 minutes to read 105K tokens, and no reliable answer inside a 16,000-token thinking budget.

## Demo video

[video/cascade3-demo.mp4](video/cascade3-demo.mp4): 24 s, 1280x720 H.264, one real prompt (Python log-line parser with two assert tests, thinking off, temperature 0) streamed from the running server in the final config, 183 tokens at **56.2 tok/s decode** (server timings). Recorded with the template from the Mistral video, scripts in [video/](video/), last frame [video/last-frame.png](video/last-frame.png), checksums in `video/SHA256SUMS`. The generated code ran and its asserts passed (checked on the same output before recording). The first take (temperature 0.3) produced a parser with a bug and was not used; the prompt was changed once, to ask for date, time, level and message separately plus asserts, and the final take was run at temperature 0 so the on-screen answer is repeatable. The video does not show the benchmark.

**Disclosure:** this is the second take. The first take, at the replay's sampling settings, produced code with a bug, so it was re-recorded at temperature 0, where the code is correct. The demo shows speed, not the quality verdict above, which stands.


## Files

- [judge-summary.md](judge-summary.md), [judge/](judge/), [judge2/](judge2/): blind packets (4 runs per scenario), score files, unblinding keys (`KEY-do-not-show-judges.json`), per-pass summaries.
- [raw/](raw/): `replay_c3.jsonl` (full transcripts), `ab20_c3_*`, `ab20h_c3_*`, `lc_c3*.jsonl`, `speed_c3*.jsonl`, `seq_c3.log` (timestamps of every stage), `downtime.log`, `logs/` (server log of the benchmark session, temperature samples, per-run console logs), `placement-tuning/` (llama-bench output and every context probe log). [raw-summary.txt](raw-summary.txt) is the table source for the A/B (the hard set is scored with `harness/hard/score.py`).
- [harness/](harness/): the unchanged Mistral-run harness plus `speed.py`, a `--think` flag in `lc_run.py`, an adapted `combine_judges.py`, and `bench/` (server wrapper, serve and probe scripts, the overnight sequencers, the temperature sampler).

Paths in these files were shortened to `~/`. Numbers are untouched.
