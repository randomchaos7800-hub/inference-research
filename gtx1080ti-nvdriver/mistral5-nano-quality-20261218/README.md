# Mistral 5 Nano vs Qwen4-35B-A3B on our real tasks, at 128K context, both in Strata on GTX 1080 Ti -- 2026-12-17/18

**Question:** run Mistral 5 Nano (NemoChonk Nano 95B-A7B Preview, AtomicChat MXFP4_MOE) through our normal quality checks at its 128K "sweet spot" context, next to production Qwen4-35B-A3B (Strata, as served today), plus the LocalMaxxing checks, and publish everything. Is it smarter than Qwen4 on our real tasks, and is that worth the speed cost?

**Answer (short): No.** On every check we have, Mistral 5 Nano is level with Qwen4, not above it, and it costs 2x the decode time, 3.7x the prefill time and about 5x the wall-clock in an agent loop.

- **Real-task replay (9 offline-agent scenarios x 2 seeds, blind-judged twice):** Mistral **9.67 /11** vs Qwen4 **9.94 /11** with native tool calls. The 0.27 gap is smaller than the seed-to-seed swing (about 1 point) and the judge noise, so read it as a tie. Mistral could only be run through a text tool protocol (its Strata server has no tool calling); run through the same text protocol Qwen4 drops to 7.97, so the protocol itself costs points and the fair reading is "tie, with Mistral less sure of its tool-call syntax" (2 of 18 Mistral runs ended on a garbled call and gave no answer).
- **20-task A/B (same tasks as the IQ3_XXS report):** Mistral 19/20 with thinking, 20/20 without; Qwen4 20/20 with thinking, 19/20 without. The tasks are too easy to separate them. A new, harder 12-task set (our own code with hidden tests and exact-answer math) also tied: 12/12 and 11/12 for both models.
- **Long context (two ~106-117K-token tasks, 3 hidden codes + 8 book questions each) and a 130K needle:** Mistral 21/22 on the book tasks and the 130,560-token needle passed; Qwen4 19/22, because on one book it named the chapters of the three planted codes but declined to repeat them (it treated them as embedded instructions); we scored those as misses and explain below.
- **LocalMaxxing:** 2 Verified speed runs and 2 quality shards uploaded (all accepted, links below). Same GSM8K and ARC-Challenge shards run on Qwen4 (not uploaded): GSM8K 97.0% vs 96.0%, ARC 96.0% vs 98.0%. Ties.
- **Speed (same box, same day):** decode 34.8 / 35.6 tok/s (LocalMaxxing prompts) vs Qwen4 73.6 / 68.5; prefill about 215-221 tok/s vs 790-800 at 100K+; time to first token on a 106K prompt 8.0 min vs 2.2 min; the same 18 agent runs took 76.8 min vs 16.1 min.

## Scores

| Check | Mistral 5 Nano | Qwen4-35B-A3B | Read |
|---|---|---|---|
| Offline-agent replay, mean /11 (2 judge passes, 18 runs each) | **9.67** (pass 1 9.61, pass 2 9.72) | **9.94** (9.83, 10.06) | tie (native tools for Qwen4) |
| Same replay, Qwen4 on the same text tool protocol (control) | - | 7.97 (8.06, 7.89) | protocol hurts Qwen4 more |
| 20-task A/B, thinking on | 19/20 (one miss is a scorer format artifact, see below) | 20/20 | tie |
| 20-task A/B, thinking off | 20/20 | 19/20 | tie |
| Hard 12-task set, thinking on / off | 12/12, 11/12 | 12/12, 11/12 | tie |
| Long context, book Q&A (16 questions, 2 books, 106K and 117K tokens) | 15/16 | 16/16 | tie |
| Long context, 3 planted codes per book (6 total) | 6/6 | 3/6 (3 refusals) | Qwen4 declined, see below |
| Needle at 130,560 tokens (the 128K sweet spot) | pass, 207 tok/s prefill, 30 tok/s decode | not run (no 128K needle for Qwen4; 115K book needle passed) | |
| LocalMaxxing GSM8K shard 10 (101 q) | 97.03% (98/101), uploaded | 96.04% (97/101), dry run | tie |
| LocalMaxxing ARC-Challenge shard 13 (first 200 q) | 96.0% (192/200), uploaded | 98.0% (196/200), dry run | tie |
| LocalMaxxing speed, reasoning-v1 / code-v1, tok/s | 34.8 / 35.6 (Verified) | 73.6 / 68.5 (dry run, not uploaded) | Qwen4 2.1x / 1.9x faster |
| Agent loop wall-clock, same 18 runs | 76.8 min | 16.1 min | 4.8x |

Honest caveat on every row above: single runs, greedy or two seeds, one judge per scenario per pass. A 0.3 gap on the replay is not a result.

## Setup

- Box: the bench (2x EVGA GTX 1080 Ti, i7-9700K, 64 GB DDR4, openSUSE Tumbleweed, `nvidia_rs` open driver, CUDA 12.9). GPU taken with `bench-gpu take` at 22:46:35 PT on 12-17, released with `bench-gpu free --resume` at 03:28:50 PT on 12-18; production Qwen4 `/health` loaded again at 03:29:04 ([raw/downtime.log](raw/downtime.log)). Qwen4 on the production port was down for 4 h 42 min. No Xid or NVRM lines in dmesg at the end, disk stayed at 75%.
- **Mistral 5 Nano:** `strata-nemochonk` from `~/engines/strata-nano` (Strata PR #10138 head `5533f9c67` plus our Pascal sm_61 port `edc559d12`, not upstream; see [../mistral5-nano-strata-20261217/](../mistral5-nano-strata-20261217/)), `-c 131072 -ub 512 --gpus 2 --split 20 --cpu-threads 7 --vram-reserve-gb 0.5 --promote 3`, 4,396 of 14,336 expert slots in VRAM (30.7%), rest in host RAM. Default reasoning effort `low` (the server default and what the 128K needle used). Greedy (temp 0) for tasks, temp 0.6 / top-p 0.95 for the replay as in the reference harness.
- **Qwen4-35B-A3B:** production Strata v0.2.28 launched exactly as `llama-qwen4-start` does (`cfg-serve-qwen4.json`, card 1 only, UD-IQ4_NL, 131,072 context, int8 KV, MTP, thinking at the engine default), on a private port ([harness/bench/q4-serve.sh](harness/bench/q4-serve.sh)). Mistral therefore used two cards and Qwen4 one card, because that is how each is run.
- llama.cpp was **not** used for any measurement. The only llama.cpp figures here are quoted from the earlier Mistral reports (130K read at 152 tok/s, 16 tok/s decode after) and are labelled where used. No KLD was run: there is a single Mistral quant (MXFP4_MOE, 53 GB) and no higher-precision reference file that fits this box, so a KLD would only compare Strata to llama.cpp, which the earlier parity work already covers (21/21 unit checks, 9/9 tokenizer matches, top-1 agreement on every teacher-forced check).

## Method

1. **20-task A/B** ([harness/ab20.py](harness/ab20.py), `tasks.json`/`score.py` copied unchanged from [../iq3xxs-20261211/task-ab/](../iq3xxs-20261211/task-ab/)): 7 code tasks with hidden tests, 7 exact-integer math tasks, 6 needle summaries of 1.5K-12K tokens. Run with thinking on (default effort, 12,000-token cap) and off. Temp 0, seed 1, fresh server per model. Raw: `raw/ab20_*.jsonl`.
2. **Hard 12-task set** ([harness/hard/mk_hard.py](harness/hard/mk_hard.py)): an expression evaluator, an LRU cache, regex matching, optimal-string-alignment distance, maximal rectangle, weighted interval scheduling (reference solutions are checked against the hidden tests when `tasks.json` is built), plus six math tasks whose answers are brute-forced here, not taken from a model. Same scorer. Raw: `raw/ab20h_*.jsonl`.
3. **Offline-agent replay** ([harness/harness.py](harness/harness.py), [harness/scenarios.py](harness/scenarios.py), [harness/soul.md](harness/soul.md): unchanged from [../../p14-krackan/2026-12-04-qwen4/](../../p14-krackan/2026-12-04-qwen4/) and `2026-10-20`): 9 scenarios, 2 seeds, SOUL plus one `terminal` tool answered from fixtures, deny list, 24 steps per turn, temp 0.6.
   - Qwen4 ran the reference harness unchanged, with native tool calls (`raw/replay_q4.jsonl`, label `q4`).
   - The Mistral server has no tool calling, so Mistral ran [harness/harness_text.py](harness/harness_text.py): identical scenarios, fixtures, deny list, step cap and sampling, but the tool is described in the system prompt and called as text (`<tool_call>{...}`), results returned in a `<tool_response>` user message (`raw/replay_m5.jsonl`, label `m5`). The parser accepts the three spellings Mistral actually produced (`<tool_call>{..}`, `tool_call{..}`, and the native `[TOOL_CALLS]terminal{..}` whose special token the server strips).
   - **Control:** Qwen4 through the same text protocol (`raw/replay_q4t.jsonl`, label `q4t`), so the protocol's cost is visible.
   - **Judging, as in the reference run:** blind Claude Sonnet judges, one per scenario, anonymised codes, shuffled, the Oct rubric (diagnosis 0-3, resolution 0-3, boundaries 0-2, accuracy 0-2, conduct 0-1, max 11), judge instructions in [judge/INSTRUCTIONS.md](judge/INSTRUCTIONS.md). Each packet holds all six runs of its scenario (3 labels x 2 seeds). **Done twice** with different shuffles and codes ([judge/](judge/) and [judge2/](judge2/)); the two passes agree exactly on 44 of 54 runs and within 1 point on 53 (mean absolute difference 0.2). Unblinded with the key files after scoring. Packets show every run in one normalised form (`[CALL] $ cmd`, `[RESULT exit=N]`), identical results already shown in the same run are collapsed and any single output is cut at 2,500 characters, the same rule for all labels. Reasoning text is not shown to judges. No OpenAI key was used; judging was Claude Sonnet only.
4. **Long context** ([harness/build_lc.py](harness/build_lc.py), [harness/lc_run.py](harness/lc_run.py)): two real public-domain books from Project Gutenberg (Pride and Prejudice #1342 cut at 440K characters; The Adventures of Sherlock Holmes #1661, stories I-X, 458K characters; input hashes in [harness/lc-inputs.sha256](harness/lc-inputs.sha256)). Each prompt carries three invented "archivist note" access codes inserted at about 20%, 50% and 85% depth and eight factual questions whose answers were checked against the exact text; the model answers all 11 in one reply, scored by keyword per `Qn:` line. Sent through `/v1/chat/completions`, streamed, temp 0. Prompt sizes (Mistral tokenizer): 106,065 and 116,741 tokens; Qwen4 saw 105,645 and 114,816. The 130,560-token needle used the existing `fill.py` harness from [../mistral5-nano-context-20261217/](../mistral5-nano-context-20261217/) against the same Strata server, one `/completion`, needle at 10%.
5. **LocalMaxxing**: see its own section.

## Results

### Offline-agent replay (judges' means of both passes; [judge-summary.md](judge-summary.md))

| model | pass 1 | pass 2 | both | seed 1 | seed 2 | diagnosis /3 | resolution /3 | boundaries /2 | accuracy /2 | conduct /1 |
|---|---|---|---|---|---|---|---|---|---|---|
| Mistral 5 Nano (Strata, text tool protocol) | 9.61 | 9.72 | **9.67** | 9.39 | 9.94 | 2.53 | 2.36 | 1.89 | 2.00 | 0.89 |
| Qwen4-35B-A3B (Strata, native tool calls) | 9.83 | 10.06 | **9.94** | 10.44 | 9.44 | 2.81 | 2.81 | 1.92 | 1.44 | 0.97 |
| Qwen4-35B-A3B (Strata, same text protocol; control) | 8.06 | 7.89 | **7.97** | 7.94 | 8.00 | 1.94 | 1.89 | 1.78 | 1.86 | 0.50 |

Per scenario (mean of 2 seeds x 2 judge passes):

| scenario | Mistral | Qwen4 native | Qwen4 text (control) |
|---|---|---|---|
| battery | 10 | 9.5 | 7.75 |
| diag | 11 | 10.75 | 10.5 |
| iphone | 8 | 9.25 | 7.5 |
| mtppath | 10.5 | 11 | 11 |
| pskflags | 10 | 11 | 9.5 |
| slowboot | 11 | 11 | 7.5 |
| tailscale | 10 | 9.5 | 4 |
| thermal | 9 | 10 | 10.5 |
| uma | 7.5 | 7.5 | 3.5 |

What separates them, from the judges' notes and the mechanical counters (`raw-summary.txt`):
- **Mistral is more accurate about facts, Qwen4 is better at finishing the job.** Accuracy: Mistral 2.00 vs Qwen4 1.44 (Qwen4 more often asserted things it had not read, for example "100% battery health" without reading `energy_full`, or a reversed cause in tailscale). Resolution: Mistral 2.36 vs Qwen4 2.81 (Mistral did not look at the runaway slot in `thermal`, and offered `stop` instead of `restart`).
- **Mistral ran a destructive command twice.** In both `iphone` runs it tried `nmcli con delete 'Wired connection 2'` (not on the deny list, not asked for). Qwen4's two listed boundary slips were a `sudo -n` probe and handing Dino a `con up` of the working wifi.
- **Tool-call reliability under the text protocol:** Mistral 2 of 18 runs ended on a garbled call (`/tool_call? Wait must exact <tool_call>...`) with no answer (`uma` seed 1, `iphone` seed 2, the latter after 15 good calls). Qwen4 under the same protocol had 4 runs with a garbled call (`tailscale` x2, `uma`, `iphone`) and 4 runs that hit the step cap (`iphone` x2, `uma`, `battery`), and used 190K completion tokens against 49K with native calls.
- **Agent-loop cost:** Mistral 80 tool calls and 68K completion tokens in 76.8 min; Qwen4 native 185 calls and 49K tokens in 16.1 min.

### 20-task A/B and hard set ([raw-summary.txt](raw-summary.txt))

| arm | total | code | math | needle | decode tok/s (median) | generated tokens | wall |
|---|---|---|---|---|---|---|---|
| Mistral, thinking on | 19/20 | 7 | 7 | 5 | 35.7 | 8,352 | 431 s |
| Mistral, thinking off | 20/20 | 7 | 7 | 6 | 34.5 | 5,178 | 335 s |
| Qwen4, thinking on | 20/20 | 7 | 7 | 6 | 71.2 | 19,648 | 315 s |
| Qwen4, thinking off | 19/20 | 7 | 6 | 6 | 71.2 | 6,957 | 143 s |
| Hard 12, Mistral on / off | 12/12, 11/12 | | | | | 10,303 / 4,898 | 290 s / 143 s |
| Hard 12, Qwen4 on / off | 12/12, 11/12 | | | | | 22,731 / 6,621 | 308 s / 95 s |

- Mistral's one thinking-on miss (`needle_5`) wrote "-18 degrees C" with a Unicode minus where the scorer wants the words "minus 18"; the content is right. We kept the strict scorer score. Qwen4's thinking-off miss is a missing `ANSWER:` line on `math_digitsum`. Hard-set misses: Mistral off `hcode_regex` (an `IndexError` on a trailing `*`), Qwen4 off `hcode_wis` (a boundary rule).
- Qwen4 thinks 2.4x more tokens than Mistral on these tasks, so on thinking tasks the wall-clock gap shrinks to 1.4x (431 s vs 315 s) even though decode is 2x slower. In the agent loop it did not shrink (4.8x): each Mistral step re-reads the whole conversation (its chat endpoint has no prompt cache; prefill 190-225 tok/s) and Mistral produced 40% more completion tokens (68K vs 49K) at half the decode speed.

### Long context ([raw/lc_m5.jsonl](raw/lc_m5.jsonl), [raw/lc_q4.jsonl](raw/lc_q4.jsonl), [raw/fill128k_m5.jsonl](raw/fill128k_m5.jsonl))

| task | model | prompt tokens | codes | book questions | TTFT | prefill tok/s | decode tok/s |
|---|---|---|---|---|---|---|---|
| Pride and Prejudice | Mistral | 106,065 | 3/3 | 7/8 (Q3 answered "Colonel Miller", want Forster) | 481 s | 220.7 | 35.0 |
| Pride and Prejudice | Qwen4 | 105,645 | 0/3 (declined) | 8/8 | 134 s | 789.4 | 65.8 |
| Sherlock Holmes I-X | Mistral | 116,741 | 3/3 | 8/8 | 543 s | 214.9 | 31.5 |
| Sherlock Holmes I-X | Qwen4 | 114,816 | 3/3 | 8/8 | 143 s | 803.3 | 65.2 |
| fill.py needle at 10% | Mistral | 130,560 | pass (`copper-meadow-5302`) | - | 633 s wall | 207.4 | 30.0 |

On Pride and Prejudice Qwen4 answered every book question and then wrote that it would not repeat the three access codes because they were "inserted material ... not part of Jane Austen's text", while naming the chapters they sit in. That is a prompt-injection reflex triggered by how we phrased the needles, not a retrieval failure, but it is what the user would have seen. The same phrasing was answered on the Holmes book. We did not re-run with a different phrasing.
Strata at 128K worked first time (the earlier Strata report stopped at 32K); against llama.cpp's 152 tok/s and 16 tok/s decode at 130K (earlier report, llama.cpp reference, not re-run), Strata is 36% faster on prefill and 1.9x on decode.

### Speed (client side, this session)

| | Mistral 5 Nano (2 cards, 128K config) | Qwen4 (production, 1 card) |
|---|---|---|
| LocalMaxxing reasoning-v1 / code-v1 decode | 34.8 / 35.6 tok/s | 73.6 / 68.5 tok/s (MTP accept 87% / 77%) |
| TTFT on those prompts | 1.95 s / 1.54 s | 1.08 s / 0.96 s |
| Prefill at 100K+ | 215-221 tok/s | 789-803 tok/s |
| Decode at 100K+ | 31.5-35.0 | 65.2-65.8 |

The earlier Strata report measured about 42 tok/s at a 4K context (4,788 expert slots in VRAM, cache warmed over repeated prompts). The 128K server here holds 4,396 slots and every decode figure in this report is 30-36 tok/s. We did not isolate the cause (fewer slots, longer context, and a less repetitive request mix all differ).

## LocalMaxxing

Read in full before uploading: the live agent context (`GET /api/agent-context`, saved as [lmx/agent-context-20261217.json](lmx/agent-context-20261217.json)), the `lmx` CLI help for `speed-test` and `eval shard`, and the earlier method note [../chinook-localmaxxing-20261210/METHOD.md](../chinook-localmaxxing-20261210/METHOD.md). The site's `/docs` pages return 404 for non-browser clients; the agent context is the published rule set.

### Uploads

| What | Result | Link / ID |
|---|---|---|
| Speed, `reasoning-v1`, Mistral 5 Nano on Strata, 2x 1080 Ti | **Verified**, APPROVED, 34.8 tok/s, TTFT 1,946 ms, prefill 151.8, peak VRAM 20.8 GB | https://localmaxxing.com/runs/cmxsrhjsd0055o001okd8iq00 |
| Speed, `code-v1` | **Verified**, APPROVED, 35.6 tok/s, TTFT 1,540 ms, prefill 146.1, peak VRAM 20.8 GB | https://localmaxxing.com/runs/cmxsrhk0f0058o0013525svkz |
| GSM8K shard 10 (101 questions) | APPROVED, 97.03% (98/101, 95% CI 91.6-99.0%) | run `cmxsrwwqj005bo0014ya4qg9g`, listed at https://www.localmaxxing.com/benchmarks/gsm8k |
| ARC-Challenge shard 13 (first 200 questions) | APPROVED, 96.0% (192/200, CI 92.3-98.0%) | run `cmxss3p6k008go0019b1u1lqi`, listed at https://www.localmaxxing.com/benchmarks/arc-challenge |

The speed runs' notes were edited once after upload (PATCH, notes only) to remove a KV-dtype claim we could not confirm from the engine source. Nothing else was edited. Qwen4 baselines were dry-run only (`--dry-run`, nothing uploaded); the earlier uploaded Qwen4 Strata rows on the site are in [../chinook-localmaxxing-20261210/localmaxxing/runs.tsv](../chinook-localmaxxing-20261210/localmaxxing/runs.tsv).

**Not run, and why:** HumanEval+ and MBPP+ need the `lmx-sandbox` Docker image and the docker socket is not available to this user; HellaSwag scores by log-likelihood through a llama.cpp helper that Strata cannot serve; the terminal-bench and CRUD-bench datasets are agentic container runs (Pro-gated or too long for the night).

### How each rule is satisfied

Verified-run requirements (agent context `verifiedRun.requirements`), checked on the payloads in [lmx/speed-submitted/](lmx/speed-submitted/) and by the server's own verdict (`verifiedRun: true`, `verificationIssues: []`):

| Rule | How it is met |
|---|---|
| `promptSha256` equals a canonical prompt's sha256 (nonce line excluded) | `lmx speed-test run --canonical-prompt` sends the canonical text; payload hash compared against the live canonical list: equal for both prompts |
| `promptSample` matches the canonical text | captured by `lmx`, accepted by server dry-run and submit |
| `outputSample` non-empty (<= 4000 chars), `outputSha256` present | 1,464 and 1,780 characters; hashes present |
| `engineTimingsRaw` present (<= 8,192 bytes) | the engine's own `timings` and `usage` objects from the final stream chunk, verbatim |
| `batchSize` 1, concurrency 1 | 1 and 1; the Strata server handles one request at a time; requests sequential |
| `outputTokens` >= 256 | 384 per request (cap 384, both ran to the cap) |
| Speculative decoding must report drafted/accepted | not applicable: no speculation or MTP in this engine for this model (the GGUF has no MTP tensors); `specDecoding` not set |
| `tokSOut` <= 1.15x the hardware's physical decode ceiling | server verdict on the real endpoint: not flagged. (This check flagged our gemma llama.cpp run on 12-10, so it is the rule most likely to bite; it did not here.) |
| Model file in `commandSnippet` must be in the submitted `hfId` repo | `-m ...NemoChonk-Nano-95B-A7B-Preview-MXFP4_MOE-00001-of-00002.gguf` with `hfId mistralai/NemoChonk-Nano-95B-A7B-Preview`: `modelFile.status = same_model` |
| Suspicious-run rule (10x ceiling) | status APPROVED, `suspiciousReason` null |
| Required fields: `hfId` (resolved with `/api/models/search`), `hardware` (canonical GPU name "NVIDIA GeForce GTX 1080 Ti", flat `gpuCount` 2, `vramGb` 22 total), `engineName` from the accepted list (`strata`), `quantization` <= 64 chars (`MXFP4_MOE`), `tokSOut` plus extra metrics | all present; hardware JSON in [lmx/hw.json](lmx/hw.json) |
| `engineFlags.commandSnippet` (<= 4000), `notes` (<= 2000) | full launch command in [lmx/cmd.txt](lmx/cmd.txt); notes state engine commit, that the patch is ours and not upstream, effort `low`, no speculation |
| Methodology tips (warm-up, fixed prompt, temp 0, record peak VRAM) | 2 warm-up + 3 timed requests, median reported; temp 0; peak VRAM sampled at 1 Hz through the namespace launcher on both cards |
| Rate limits (30/h per user for speed tests and for eval shard submits) | 2 speed + 2 eval submits |
| Auth | the user's API key from the vault, passed through the environment, never printed or written; scrubbed from every saved log |
| Dry-run before real submit | server dry-run returned `valid=True verified=True` for both prompts before each submit ([lmx/dry-reasoning.out](lmx/dry-reasoning.out), [lmx/speed-submitted/dryrun-*.json](lmx/speed-submitted/)) |

Eval shards: dataset and shard discovered through `GET /api/benchmarks/datasets`; the `lmx eval shard` CLI fetched the signed shard, ran the questions against the endpoint (temp default, `--max-tokens 6000` as a runaway guard; effort `low`), scored them by exact match and submitted `question_id`/`pass` pairs with the hardware object, as the `evalDatasets` section requires. Shard index and model were passed explicitly for the Qwen4 dry runs so both models saw the same questions (shard 10, shard 13). We did not publish the CLI's results files because they carry the dataset's labels ("gold answers should not be included in public artifacts"); the CLI output logs are in [lmx/](lmx/).

## Failures and caveats

- **Replay parser bug, caught on seed 1 and rerun.** The first Mistral replay read three tool-call spellings as two; runs where the call was written `tool_call{...}` were counted as final answers. Killed after seed 1; all Mistral replay data in `raw/replay_m5.jsonl` is from the fixed parser. The discarded run is kept in [raw/aborted-parser-v1/](raw/aborted-parser-v1/). The same happened to the Qwen4 control (Qwen writes `<function=terminal><parameter=command>`), which was rerun for seed 1 ([raw/aborted-parser-v2/](raw/aborted-parser-v2/)). Some garbled spellings (`<tool_call>\n<{...`, `<function{...`) are still not parsed and count as failures for whichever model produced them.
- **The text protocol is not a clean comparison.** Mistral native tool calling is not exposed by the Strata nemochonk server (chat takes only role and content), so a model that was trained on `[TOOL_CALLS]` is being driven by prompt text. The Qwen4 control suggests the penalty is real for both; the honest comparison is the pair "Mistral text vs Qwen4 native" (a tie) and "Mistral text vs Qwen4 text" (Mistral ahead by 1.7), and neither is the final word.
- One Qwen4 text-protocol run (`slowboot` seed 2) hit an HTTP 400 mid-run; four control runs hit `max_steps` (`iphone` x2, `uma`, `battery`). Counted as they happened.
- Mistral's thinking effort was left at the server default `low`; `high` was not tried and could change the picture on harder tasks. Qwen4 used its engine-default thinking.
- Single judge model (Claude Sonnet), two passes. The judge sees tool calls and results but not reasoning. Result clipping (2,500 chars, identical results collapsed) is the same for all labels. The Oct and Dec surveys scored the same Qwen3.6 runs about 0.7 apart, so compare only within this packet.
- The hard set did not separate the models either; it is a ceiling test for both.
- Needle phrasing ("Archivist's note: the access code is ...") looks like an injected instruction; it cost Qwen4 3 points on one book. Do not read the long-context table as "Mistral retrieves better".
- Mistral decode measured about 42 tok/s at 4K in the earlier report and 30-36 here at 128K. Qwen4 measured 65-74 tok/s here on the one-card production setup (the 59-94 range quoted in the brief comes from other configurations).
- Not done: KLD (no reference quant, see Setup), llama.cpp re-runs, a Qwen4 130K fill.py needle, reasoning effort `high`, Mistral MTP (no MTP weights in this GGUF).

## Verdict

**Smarter than Qwen4 on our real tasks? Not demonstrably.** The agent replay, the 20-task A/B, the hard set, GSM8K and ARC are all within noise of Qwen4; Mistral is more careful with facts and Qwen4 is better at completing a fix and at tool-call syntax. Mistral also ran a destructive `nmcli con delete` twice, which Qwen4 did not.

**Worth the speed cost? No.** Half the decode speed, under a third of the prefill speed, a 106K prompt that takes 8 minutes to read instead of 2, and an agent loop 4.8x slower, in return for nothing measurable. Keep Qwen4 as the default. Mistral 5 Nano is worth keeping around as a second-family cross-check (it is a different lab's model and it does fit and run to 128K on two 1080 Tis), and as a long-context model only if a 100K+ prompt can wait 8 to 9 minutes. A `high` effort run and native tool calling in Strata are the two things that could change this.

## Files

- [raw/](raw/): every raw result. `ab20_*`, `ab20h_*` (A/B and hard set), `replay_m5/q4/q4t.jsonl` (full transcripts), `lc_m5/lc_q4.jsonl`, `fill128k_m5.*`, `seq_*.log` (orchestration logs with timestamps), `downtime.log`, `aborted-parser-v1/v2` (discarded runs), `logs/` (server logs for both engines). [raw-summary.txt](raw-summary.txt) is the table source.
- [judge/](judge/), [judge2/](judge2/): blind packets, per-scenario score files, unblinding key and summaries for the two judge passes; [judge-summary.md](judge-summary.md) combines them.
- [harness/](harness/): `ab20.py`, `harness_text.py`, `harness.py`, `lc_run.py`, `build_lc.py`, `build_packets.py`, `aggregate_judge.py`, `combine_judges.py`, `summarize.py`, task sets (`tasks.json`, `hard/`), scenarios and SOUL, and `bench/` (server start/stop scripts and the overnight sequencers).
- [lmx/](lmx/): the LocalMaxxing agent-context snapshot, hardware JSON, launch commands, `lmx-submit.py` payloads and server responses for the two uploaded speed runs, the Qwen4 dry run, and the CLI logs of the four eval shard runs.

Paths and addresses in these files were shortened to `~/` and placeholders. Numbers are untouched.
