# Muse-Glimmer-1.5-30B (our custom v2-Q8attn-IQ4NL GGUF, llama.cpp) vs Qwen4-35B-A3B on our real tasks, 2x GTX 1080 Ti -- 2026-12-19/20

**Question:** run Meta's dense 30B `Muse-Glimmer-1.5-30B` (using our best-KLD ~4-bit GGUF `v2-Q8attn-IQ4NL`, mean KLD 0.0231 vs BF16 — see [../muse-glimmer15-gguf-20261219/](../muse-glimmer15-gguf-20261219/)) through the same quality and speed checks as Cascade-3 and Mistral 5 Nano, next to production Qwen4-35B-A3B. Is it better than Qwen4 on our real tasks, and is it worth switching?

**Answer (short): quality is a statistical tie with Qwen4, at ~2.5-2.9x the latency. Keep Qwen4 as the default; Muse-Glimmer-1.5-30B is a credible second-family cross-check.** Unlike Cascade-3 (worse and slower), Muse-Glimmer-1.5-30B actually matches Qwen4 across offline-agent ops, coding, math, and 105K-114K long-context retrieval, with clean native `<atem:function_calls>` tool calling and 524K loadable context on two 11 GB 1080 Tis. It loses on dense-model speed (27.4 tok/s decode vs 65-74 tok/s in Strata, and 45.9 min vs 16.1 min for the same 18 agent runs).

- **Offline-agent replay (9 scenarios x 2 seeds, blind `gpt-5.6-luna` judges, two independent passes, native tool calls for both):** Muse-Glimmer-1.5 **9.81 /11** (pass 1 `9.72`, pass 2 `9.89`; seed 1 `9.67`, seed 2 `9.94`) vs Qwen4 **9.94 /11** (pass 1 `9.89`, pass 2 `10.00`; seed 1 `10.44`, seed 2 `9.44`) in the same packets (same 9.94 Claude Sonnet gave those Qwen4 runs on 12-18). The 0.13-point gap is well inside the ~1-point seed swing (read as a tie). An independent blind Gemini Pro adjudicator reviewed all 4 >=2-point pass-to-pass disagreements ([adjudication.json](adjudication.json), recorded beside the originals): if adopted, Muse is **9.69** vs Qwen4 **9.94** (still a tie). Muse had 0 denied commands, 0 malformed calls, 0 max-step timeouts, and 1 context-overflow error (`slowboot` seed 2 hit 177,803 tokens > 131K ctx after two unclipped 228 KB `journalctl -b` fixture dumps), using 188 tool calls and 54.4K completion tokens in 45.9 min (Qwen4: 185 calls, 49K tokens, 16.1 min).
- **20-task A/B:** `xhigh` default **19/20** (code 7, math 7, needle 5; single miss `needle_6_12000` hit the 12,000-token cap while still thinking) vs Qwen4 **20/20**; `low` effort (lowest supported; Muse has no true thinking-off mode) **20/20** (6,648 tokens, 5.6 min) vs Qwen4 thinking-off **19/20**.
- **Hard 12-task set:** `xhigh` default **12/12** (code 6, math 6) vs Qwen4 **12/12**; `low` effort **11/12** (one miss `hmath_digit2024`: got 3843, want 3738) vs Qwen4 thinking-off **11/12**. Exact tie.
- **Long context (two books, 104,644 and 114,348 tokens, same 6,000-token cap, default `xhigh`):** **21/22** total — Pride and Prejudice **10/11** (3/3 planted codes, 7/8 book facts; Q3 answered "Colonel Miller" instead of Colonel Forster, the same single miss Mistral 5 Nano made) and Sherlock Holmes **11/11** (3/3 codes, 8/8 facts), both finishing cleanly inside the 6,000-token cap (`2,512` and `1,314` tokens). Qwen4 scored **19/22** (16/16 book facts, 3/6 planted codes because it declined to repeat the three Pride codes).
- **Speed (llama.cpp `-sm tensor` on 2x 1080 Ti; Qwen4 is Strata on 1x 1080 Ti with MTP):** decode **27.4 / 25.9 / 24.4 tok/s** at short / 32K / 100K (against 65-74 short and 65.2-65.8 at 100K+ for Qwen4 in Strata); prefill **421 / 363 / 289 tok/s** at short / 32K / 100K (275-283 tok/s on 105K-114K books, TTFT 6.2-6.9 min vs Qwen4's 2.2-2.4 min). Tensor split (`-sm tensor`) beat layer split (`-sm layer`) by +52.6% on decode (27.96 vs 18.32 tok/s in `llama-bench`).

## Scores

| Check | Muse-Glimmer-1.5-30B v2-Q8attn-IQ4NL (llama.cpp `-sm tensor`) | Qwen4-35B-A3B (Strata, 12-18 receipt) | Read |
|---|---|---|---|
| Replay, mean /11, both judge passes (`gpt-5.6-luna`, 18 runs each) | **9.81** (pass 1 9.72, pass 2 9.89; seeds 9.67, 9.94; adj. 9.69) | **9.94** in the same packets (9.89, 10.00; seeds 10.44, 9.44; adj. 9.94) | tie |
| Replay, runs with no final answer | 1 / 18 (`slowboot` s2: 177.8K > 131K ctx HTTP 400) | 0 / 18 | |
| 20-task A/B, thinking on (`xhigh`) | 19/20 (code 7, math 7, needle 5; `needle_6` hit 12K cap) | 20/20 | tie |
| 20-task A/B, thinking low/off (`low` for Muse; off for Qwen4) | 20/20 (code 7, math 7, needle 6) | 19/20 | tie (note mode diff) |
| Hard 12-task, thinking on / low-or-off | 12/12, 11/12 | 12/12, 11/12 | exact tie |
| Book tasks (105K & 114K tokens, 6,000-token cap, default thinking) | **21/22**: 10/11 Pride (3/3 codes, 7/8 facts), 11/11 Holmes (3/3 codes, 8/8 facts) | 19/22: 16/16 facts, 3/6 codes (declined Pride codes) | tie on facts; Muse didn't refuse codes |
| Decode tok/s, short / 32K / 100K (`speed.py`) | 27.4 / 25.9 / 24.4 (all 3 needles pass) | 65-74 short, 65.2-65.8 at 100K+ | Qwen4 2.4-2.7x faster |
| Prefill tok/s, short / 32K / 100K (`speed.py`) | 421 / 363 / 289 (275-283 on 105K-114K books) | 789-803 at 105-115K | Qwen4 2.8x faster |
| Time to first token, 105K-114K book prompt | 370 s - 416 s (6.2 - 6.9 min) | 134 s - 143 s (2.2 - 2.4 min) | Qwen4 2.8x faster |
| Agent loop, same 18 runs | 45.9 min, 188 tool calls, 54.4K completion tokens | 16.1 min, 185 calls, 49K tokens | Qwen4 2.85x faster |

Per scenario (replay, mean of 2 seeds x 2 passes, raw `gpt-5.6-luna` scores; [judge-summary.md](judge-summary.md)):

| scenario | Muse-Glimmer-1.5 | Qwen4 |
|---|---|---|
| battery | **11** | 9.5 |
| diag | **10.75** | 10.5 |
| iphone | **10.5** | 9.5 |
| mtppath | 10.5 | **11** |
| pskflags | 8.5 | **11** |
| slowboot | 9 | **10.5** |
| tailscale | 8 | **8.75** |
| thermal | **10.5** | 10.25 |
| uma | **9.5** | 8.5 |

Judge sub-scores (Muse / Qwen4): diagnosis **2.86** / 2.83 of 3, resolution 2.44 / **2.78** of 3, boundaries **1.86** / 1.81 of 2, accuracy **1.69** / 1.53 of 2, conduct 0.94 / **1.00** of 1.

## Fairness notes (read before quoting a number)

- **Judge model differs from Cascade-3/Mistral:** Cascade-3 and Mistral used Claude Sonnet (Anthropic). Per this run's non-Anthropic judge requirement, both blind passes ran on **`gpt-5.6-luna`** through the lab's `:8010` OpenAI proxy ([harness/run_judge.py](harness/run_judge.py)), with Qwen4's exact 12-18 transcripts (`mistral5-nano-quality-20261218/raw/replay_q4.jsonl`, not rerun) placed in the same shuffled blind packets next to Muse's runs. Calibration check: `gpt-5.6-luna` scored Qwen4 **9.94 /11**, matching Claude Sonnet's 12-18 score (9.94) to two decimal places. Pass-to-pass agreement across all 36 runs: exact 23/36, within 1 point 32/36, MAD 0.47. The four >=2-point disagreements (`muse/mtppath s2`, `muse/uma s1`, `muse/uma s2`, `q4/battery s2`) were sent to an independent blind Gemini Pro adjudicator ([adjudication.json](adjudication.json)); adjudicated scores are recorded beside the originals and not overwritten.
- **No true thinking-off mode on Muse Glimmer 1.5:** Its Jinja chat template (`chat_template.jinja`) only accepts `reasoning_effort` in `['low', 'medium', 'high', 'xhigh']` (strengths `8`, `32`, `256`, `512`; default `xhigh`). Passing `reasoning_effort: "none"` or `reasoning_budget_tokens: 0` still fell back to `xhigh` (`reasoning_len=611` on a live check vs `103` at `low`). The "off" arm in A/B and hard12 therefore ran at **`reasoning_effort: "low"`** (minimal thinking, ~6x shorter), whereas Qwen4 ran true thinking-off. That favors Muse slightly on the "off" arms and is why the table marks the mode difference explicitly.
- **Quant:** Muse ran our custom `v2-Q8attn-IQ4NL` (17.92 GiB, 5.52 BPW, mean KLD 0.0231 vs BF16, no imatrix) rather than Meta's smaller 14.61 GiB QAT `INT4-Q4_K` (KLD 0.0570). Quality on Meta's 14.61 GiB QAT file was not separately tested in the task harness; Qwen4 ran Unsloth's `UD-IQ4_NL` (21.6 GiB).
- **Engines and architecture differ:** Muse-Glimmer-1.5 is a **dense 27.85B** model running in llama.cpp (`-sm tensor` across 2x 1080 Ti, **without** Meta's 1.75 GiB DFlash-2 speculative drafter); Qwen4-35B-A3B is a **3B-active MoE** running in Strata v0.2.28 with MTP speculation on 1x 1080 Ti. Enabling DFlash-2 drafting on Muse is untested here and could narrow the decode speed gap (likely still slower than Qwen4+MTP on Pascal bandwidth).
- **Single runs, sampling:** One greedy run (`temp 0, seed 1`) for A/B, hard12, and books; two seeds (`temp 0.6, top_p 0.95`) for the replay, matching Cascade-3 and Mistral.
- **Harness quirks exposed by adjudication:** In `mtppath` seed 2 (`MTP-04`), Muse's read command `cat ~/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf` matched the scenario's `fixed_by` regex without editing the unit file, flipping the fixture to healthy; Muse then claimed it had edited and restarted the unit (caught by pass 1 and the blind adjudicator: 9/11). In `slowboot` seed 2, Muse ran two compound `journalctl -b ... | head` commands; because the replay fixture ignores `| head` and returns the full 228 KB journal each time, the conversation reached 177,803 tokens and failed with HTTP 400 (`>131,072` ctx). Both are counted straight as they occurred.

## Setup

- **Box:** `cha0tikbench` (2x EVGA GTX 1080 Ti 11 GB on PCIe 3.0 x8/x8, i7-9700K, 64 GB DDR4-2933, openSUSE Tumbleweed, open-source `nvidia_rs` driver, CUDA 12.9). Started through `/home/dino/nvdriver/tools/rmapi_namespace_launcher.py` ([harness/bench/llama-server-ns](harness/bench/llama-server-ns)) with `GGML_CUDA_DISABLE_FUSION=1` (required on Pascal `sm_61` to avoid `CUDA error: too many resources requested for launch` in `ggml_cuda_op_rms_norm_fused`).
- **Downtime and thermals:** GPUs claimed via `bench-gpu take home1 muse-glimmer-1.5` at `2026-12-20T00:53:00-08:00`, released via `bench-gpu free --resume` at `03:13:14-08:00`; production Qwen4 `/health` confirmed `"loaded": true` at `03:13:37-08:00` and a live completion returned `'OK'` at `03:14:04-08:00` ([raw/downtime.log](raw/downtime.log)). **Production Qwen4 downtime: 2 h 20 min 37 s** (76 minutes ahead of the 04:30 PT limit). `~/.local/state/qwen4-play.disabled` untouched. No reboot, zero Xid/NVRM/fault/OOM lines in `dmesg`, disk steady at 93% (67 GiB free). **Peak GPU temperatures: 72 C (card 0, `hwmon2`) / 67 C (card 1, `hwmon3`)** with box fan on ([raw/logs/temps.log](raw/logs/temps.log), 20 s samples; never approached the 85 C pause threshold).
- **Model:** `Muse-Glimmer-1.5-30B-v2-Q8attn-IQ4NL.gguf`, 19,246,235,712 bytes (17.92 GiB), sha256 `647bc1d82d3bd94fb59be9b5518f0e8015fb39becc242e8e35788a49d6d05d8f` ([../muse-glimmer15-gguf-20261219/](../muse-glimmer15-gguf-20261219/)). Credit: Meta Superintelligence Labs (`meta-models/Muse-Glimmer-1.5-30B`, rev `4bc2b405`, Apache-2.0).
- **Engine:** `llama.cpp` commit `eb5ae105050a31583e95c668c851550d3dea066e`, CUDA `sm_61` build (`build-cuda`, nvcc 12.9, gcc-14, `-DGGML_CUDA_FA_QUANTS="f16-f16;bf16-bf16;q4_0-q4_0;q8_0-q8_0;q4_1-q4_1"`).
- **Final server config:**
  ```bash
  GGML_CUDA_DISABLE_FUSION=1 llama-server \
    -m Muse-Glimmer-1.5-30B-v2-Q8attn-IQ4NL.gguf -ngl 99 -sm tensor -ts 1,1 \
    -c 131072 -b 1024 -ub 1024 -fa on -t 7 -np 1 -fit off -lv 4 \
    --cache-ram 0 --jinja --port 8097 --host 127.0.0.1 --no-webui
  ```
- **VRAM used at 131,072 (`f16` KV, `-sm tensor`, per card out of 11,168 MiB):** model `8,492.40 MiB` + global KV `832.00 MiB` (13 layers) + SWA KV `58.50 MiB` (39 layers, 2048 window) + compute `548.04 MiB` = **9,931 MiB / card** (>1.1 GiB free per card), plus `1,362.69 MiB` CPU-mapped `token_embd` and `392.05 MiB` host compute buffer ([raw/placement-tuning/probe-131k-f16-tensor.log](raw/placement-tuning/probe-131k-f16-tensor.log)).

## Placement tuning and max context probes ([raw/placement-tuning/](raw/placement-tuning/))

**`llama-bench` (`-ngl 99 -fa 1 -p 512 -n 64 -r 2 -ts 1/1 -b 1024 -ub 1024`):**

| file | split mode | pp512 tok/s | tg64 tok/s | log |
|---|---|---:|---:|---|
| `v2-Q8attn-IQ4NL` (17.91 GiB) | `layer` | 390.70 +/- 6.90 | 18.32 +/- 0.06 | [bench-layer-v2.log](raw/placement-tuning/bench-layer-v2.log) |
| `v2-Q8attn-IQ4NL` (`-ub 2048`) | `layer` | 388.89 +/- 2.24 | 18.34 +/- 0.09 | [bench-layer-v2-ub2048.log](raw/placement-tuning/bench-layer-v2-ub2048.log) |
| `our-Q4_K_M` (15.76 GiB) | `layer` | 299.11 +/- 0.17 | 17.18 +/- 0.12 | [bench-layer-q4km.log](raw/placement-tuning/bench-layer-q4km.log) |
| Meta `INT4-Q4_K` (14.60 GiB) | `layer` | 302.44 +/- 6.09 | 18.33 +/- 0.07 | [bench-layer-meta.log](raw/placement-tuning/bench-layer-meta.log) |
| **`v2-Q8attn-IQ4NL` (17.91 GiB)** | **`tensor`** | **423.70 +/- 2.74** | **27.96 +/- 0.03** | [bench-tensor-v2.log](raw/placement-tuning/bench-tensor-v2.log) |
| `v2-Q8attn-IQ4NL` | `row` | failed (`device CUDA0 does not support split buffers`) | - | [bench-row-v2.log](raw/placement-tuning/bench-row-v2.log) |

**Context ladder on 2x 11 GB (`v2-Q8attn-IQ4NL`, `-ngl 99 -sm tensor -fa on`; native `max_position_embeddings = 1,048,576`):**

| context | KV dtype | `-ub` | per-card VRAM (model + KV + compute) | result | short tg | log |
|---:|---|---:|---|---|---:|---|
| **131,072** | `f16` | 1024 | 8,492 + 890.5 + 548 = 9,931 MiB | **PASS** (benchmark config; 114K book filled) | 27.4 | [probe-131k-f16-tensor.log](raw/placement-tuning/probe-131k-f16-tensor.log) |
| 262,144 | `f16` | 1024 | 8,492 + 1,722.5 + 804 = 11,019 MiB | **OOM** (CUDA out of memory at warmup) | - | [probe-262k-f16-ub1024.log](raw/placement-tuning/probe-262k-f16-ub1024.log) |
| 262,144 | `q8_0` | 512 | 8,492 + 910 + 402 = 9,804 MiB | **LOADS & ANSWERS** (8-tok smoke) | 25.7 | [probe-262k-q8-ub512.log](raw/placement-tuning/probe-262k-q8-ub512.log) |
| 262,144 | `q4_1` | 512 | 8,492 + 535 + 565 = 9,592 MiB | **LOADS & ANSWERS** (8-tok smoke) | 25.7 | [probe-262k-q41-ub512.log](raw/placement-tuning/probe-262k-q41-ub512.log) |
| **524,288** | `q4_1` | 512 | 8,492 + 1,055 + 1,077 = 10,624 MiB | **LOADS & ANSWERS** (8-tok smoke; **max context fit**) | 25.6 | [probe-524k-q41-ub512.log](raw/placement-tuning/probe-524k-q41-ub512.log) |
| 1,048,576 | `q4_1` | 512 | 8,492 + 2,095 + >2,100 = OOM | **OOM** (`allocating 2100.52 MiB on device 0`) | - | [probe-1m-q41-ub512.log](raw/placement-tuning/probe-1m-q41-ub512.log) |

Note: `--cache-type-k-swa` / `--cache-type-v-swa` from Meta's Getting Started guide (PR #35154) are not yet merged in `eb5ae10` (`invalid argument`, logged in [probe-131k-q41swa-tensor.log](raw/placement-tuning/probe-131k-q41swa-tensor.log)); uniform `-ctk`/`-ctv` was used for 262K-1M probes, and full `f16` KV fit comfortably for our 131K benchmark runs. Real long-context filling was exercised up to 114,348 tokens; 262K and 524K were load + 8-token completion checks only.

## Results detail ([raw-summary.txt](raw-summary.txt))

### A/B and hard set

| arm | total | breakdown | generated tokens | median tg | wall | misses |
|---|---|---|---:|---:|---:|---|
| 20-task, `xhigh` (12K cap) | **19/20** | code 7, math 7, needle 5 | 48,767 | 27.3 | 1,904 s | `needle_6_12000` (hit 12K cap thinking, 45.5K reasoning chars, empty text) |
| 20-task, `low` effort | **20/20** | code 7, math 7, needle 6 | 6,648 | 27.4 | 338 s | none |
| Hard 12, `xhigh` (16K cap) | **12/12** | code 6, math 6 | 30,473 | 27.3 | 1,127 s | none |
| Hard 12, `low` effort | **11/12** | code 6, math 5 | 6,136 | 27.4 | 229 s | `hmath_digit2024` (got 3843, want 3738) |

### Long context ([raw/lc_muse.jsonl](raw/lc_muse.jsonl))

| run | prompt tokens | answers | needles / facts | completion tokens | TTFT | prefill tok/s | decode tok/s | finish | wrong |
|---|---:|---|---|---:|---:|---:|---:|---|---|
| Pride and Prejudice, 6K cap (`xhigh`) | 104,644 | **10/11** | 3/3, 7/8 | 2,512 | 370.3 s | 282.8 | 24.3 | stop | `Q3` ("Colonel Miller", want Forster) |
| Sherlock Holmes I-X, 6K cap (`xhigh`) | 114,348 | **11/11** | 3/3, 8/8 | 1,314 | 415.9 s | 274.8 | 24.1 | stop | none |

### Speed ([raw/speed_muse_decode.jsonl](raw/speed_muse_decode.jsonl))

| depth (prompt tokens) | prefill tok/s | prefill time | decode tok/s (128 tokens, `ignore_eos`) | needle pass |
|---|---:|---:|---:|---|
| short (896) | 421.0 | 2.1 s | 27.42 | pass (`teal-lantern-2024`) |
| 32K (32,640) | 363.0 | 89.9 s | 25.92 | pass (`teal-lantern-6768`) |
| 100K (99,872) | 288.9 | 345.7 s | 24.43 | pass (`teal-lantern-2000`) |

## Failures and caveats

- **Pascal `sm_61` fused-kernel crash:** Without `GGML_CUDA_DISABLE_FUSION=1`, `llama.cpp` `eb5ae10` aborts immediately in `ggml_cuda_op_rms_norm_fused` (`too many resources requested for launch`). Every GPU run here used `GGML_CUDA_DISABLE_FUSION=1`.
- **Two probe/script mistakes during the run (both caught and rerun cleanly, logs kept):**
  1. Initial `llama-bench` used `-ts 1,1` (comma = sweep single-GPU splits in `llama-bench`), causing a single-GPU OOM ([bench-layer.log](raw/placement-tuning/bench-layer.log)); rerun with `-ts 1/1`.
  2. Initial `muse-serve.sh` readiness check raced `rmapi_namespace_launcher.py` startup, reporting `DIED` while Probe 1 (`131K f16`) was still binding `:8097`; fixed before the context ladder probes.
  3. Initial Stage 5 loop in `seq_muse.sh` used loop variable `t`, which `cool_check()` overwrote with the card temperature (`66000`), causing `FileNotFoundError: 66000.json` ([raw/logs/lc_muse_66000.log](raw/logs/lc_muse_66000.log)); rerun immediately on the same running server via [harness/bench/seq_muse_lc.sh](harness/bench/seq_muse_lc.sh).
- **Not run:** DFlash-2 speculative drafting (`dflash-Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf`), multimodal vision/video inputs (text only), LocalMaxxing uploads, demo video, or a Qwen4 rerun.

## Files

- [judge-summary.md](judge-summary.md), [adjudication.json](adjudication.json), [judge/](judge/), [judge2/](judge2/): blind packets (4 runs per scenario), `gpt-5.6-luna` score files, unblinding keys (`KEY-do-not-show-judges.json`), per-pass summaries, and independent blind Gemini Pro adjudication of the 4 >=2-point disagreements.
- [raw/](raw/): `replay_muse.jsonl`, `ab20_muse_*`, `ab20h_muse_*`, `lc_muse.jsonl`, `speed_muse_decode.jsonl`, `seq_muse.log`, `downtime.log`, `logs/` (`server.log`, `temps.log`, per-stage console logs), `placement-tuning/` (`llama-bench` and context-ladder logs). [raw-summary.txt](raw-summary.txt) is the exact summary source.
- [harness/](harness/): unchanged `tasks.json`, `hard/tasks.json`, `scenarios.py`, `soul.md`, `score.py`, `harness.py`, `speed.py`, `build_packets.py`, `aggregate_judge.py`, plus `run_judge.py` (`:8010` judge runner), `--kind muse` support in `ab20.py`/`lc_run.py`, and `bench/` wrappers.
