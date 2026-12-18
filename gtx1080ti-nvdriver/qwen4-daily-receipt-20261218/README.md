# Qwen4-35B-A3B daily speed on Strata, 2x GTX 1080 Ti box (2026-12-18)

**Question:** what does production Qwen4 35B-A3B actually generate, day to day, on the bench's GTX 1080 Ti under the open nvdriver driver? (A quick check on 12-17 gave 59.1 / 68.0 / 69.7 tok/s on a 400-token story, and we want a receipt the sites can cite.)

**Answer:** **median 61.95 tok/s generation over 14 requests, min 57.9, max 65.0** (server's own `predicted_per_second`). So "about 58–65 tok/s" is what this run supports. The earlier "59–70" claim is not reproduced at its top end: nothing here exceeded 65.0, and the lowest request (57.9) is just under 59. The 12-17 quick check's 68–69.7 tok/s samples were all single story runs; this mixed workload didn't reach them. We don't fit the numbers to the claim.

## Method

- Target: the live production service `llama-qwen4.service` (Strata, OpenAI-compatible `/v1/chat/completions` on port 8040), measured without stopping it or taking the GPU. Nothing else was loaded on the card during the run; the service had been up since 05:24:38 PST.
- Client: [receipt.py](receipt.py), sequential (one request at a time), `temperature 0.7`, default chat template (the model's reasoning phase counts as generated tokens, as in production use). Every prompt gets a unique random prefix so prompt caching can't help prefill. The API key is read from the environment and is never printed or written to any file here.
- 14 requests in this order: (short_chat, story_400, coding, prompt_4k) x 3, then story_400, coding. `max_tokens`: 200 short, 450 story and coding, 150 for the long-prompt case.
  - **short_chat**: two-sentence factual answer.
  - **story_400**: "a story of about 400 words" (450 token cap; all hit the cap).
  - **coding**: Python interval-merge function with docstring and tests.
  - **prompt_4k**: a synthetic 3,967-token log followed by "summarize in three sentences".
- Recorded per request: the server's `timings` object (`predicted_per_second`, `prompt_per_second`, `predicted_n`, `prompt_n`, draft acceptance), `usage`, wall time, and GPU temperature from the nvdriver hwmon nodes before and after (nvidia-smi is blocked by nvdriver; hwmon2 = card 0 at 01:00.0, idle; hwmon3 = card 1 at 02:00.0, the one serving Qwen4).
- Run time: 2026-12-18 05:42:56 to 05:44:26 PST (about 90 s).

## Server config (as run)

- Service: `llama-qwen4.service` → `/usr/local/bin/llama-qwen4-start` with `QWEN4_ENGINE=strata` (the default), through the nvdriver namespace launcher on card 1 (`02:00.0`), `--host <bench LAN IP> --port 8040 --offline`.
- Python server: `python -m serve.server --engine strata --config /home/dino/engines/cfg-serve-qwen4.json`.
- Engine binary: `/home/dino/engines/strata/build-q4lite/strata` (reports `strata 0.1.75.0`, built 2026-12-07 07:16, sha256 `a981ab20644b737425918563e9b3bbb8d1663a2043547db4b5c00aa124d48459`). Source tree: Strata `v0.2.28-1-gc473bd861` (HEAD `c473bd861817a44dea6eae66c524bb27b30b0901`, 2026-12-11 "iq3xxs: Strata GPU down kernels...").
- Model: Qwen4-35B-A3B UD-IQ4_NL (trunk 40 layers pack), 128K context (`--max-context 131072`), int8 KV, MTP drafter, `--spec 2`, `--expert-cache auto`, `--prefill 4096`, `--vram-reserve-mib 512`.
- [cfg-serve-qwen4.json](cfg-serve-qwen4.json) is the exact config file (no secrets in it).
- Host: i7-9700K, 64 GB DDR4, kernel 7.3.6-2-default, `nvidia_rs` open driver, GTX 1080 Ti memory clock raised per the main README.

## Results (14 requests)

| # | case | prompt tokens | prefill tok/s | generated | **decode tok/s** | wall s | GPU temp after, card0 / card1 (C) |
|---|---|---|---|---|---|---|---|
| 1 | short_chat | 53 | 90.0 | 189 | **57.9** | 3.87 | 56 / 65 |
| 2 | story_400 | 56 | 94.6 | 450 | **65.0** | 7.52 | 56 / 66 |
| 3 | coding | 51 | 81.3 | 450 | **63.2** | 7.76 | 55 / 66 |
| 4 | prompt_4k | 3967 | 877.6 | 150 | **59.0** | 7.07 | 56 / 66 |
| 5 | short_chat | 51 | 79.6 | 159 | **59.4** | 3.32 | 56 / 66 |
| 6 | story_400 | 55 | 95.0 | 450 | **63.3** | 7.7 | 56 / 66 |
| 7 | coding | 49 | 79.7 | 450 | **60.9** | 8.02 | 56 / 66 |
| 8 | prompt_4k | 3967 | 878.8 | 150 | **57.9** | 7.11 | 56 / 67 |
| 9 | short_chat | 52 | 88.9 | 200 | **59.1** | 3.98 | 56 / 67 |
| 10 | story_400 | 55 | 94.3 | 450 | **63.9** | 7.64 | 56 / 67 |
| 11 | coding | 51 | 79.7 | 450 | **61.3** | 7.99 | 56 / 66 |
| 12 | prompt_4k | 3967 | 893.8 | 150 | **62.6** | 6.84 | 56 / 67 |
| 13 | story_400 | 57 | 85.6 | 450 | **64.3** | 7.66 | 56 / 67 |
| 14 | coding | 52 | 90.1 | 450 | **63.5** | 7.67 | 56 / 67 |
| statistic | decode tok/s |
|---|---|
| **median (n=14)** | **61.95** |
| min | 57.9 |
| max | 65.0 |
| mean | 61.5 |

| case | n | median | min | max |
|---|---|---|---|---|
| short_chat | 3 | 59.1 | 57.9 | 59.4 |
| story_400 | 4 | 64.1 | 63.3 | 65.0 |
| coding | 4 | 62.25 | 60.9 | 63.5 |
| prompt_4k | 3 | 59.0 | 57.9 | 62.6 |

Prefill: the three 3,967-token prompts prefilled at 877.6 / 878.8 / 893.8 tok/s (median 878.8). Prompts of ~50 tokens report 80–95 tok/s, which is fixed per-request overhead, not a throughput figure. Median MTP draft acceptance was 74%. Card 1 (serving) sat at 56–67 C, card 0 (idle) at 56 C.

## Caveats

- Short answers (150–200 tokens) are slightly slower (57.9–59.4) than long generations (63–65); speculative decoding warms up inside a request. With n = 3 to 4 per case the per-case ranges are indicative only.
- Other receipts measured higher on their own prompts: [mistral5-nano-quality-20261218](../mistral5-nano-quality-20261218/) saw 68.5 / 73.6 tok/s on Qwen4 in Strata. Different prompts and sampling, same service; speed depends on content (draft acceptance).
- One machine, one 90 s window, default sampling. Speed depends on content (draft acceptance).
- A preliminary pass of the same script minutes earlier (the long prompt was 4,970 tokens instead of 3,967) gave 54.6 to 65.8 tok/s, median 61.7 (console log: [prelim-run.log](prelim-run.log); its raw JSONL was overwritten by the final run). It is consistent with the final run; we report the final run.

## Files

- [receipt.py](receipt.py): client. [results.jsonl](results.jsonl): raw per-request JSON lines (timings, usage, temps). [run.log](run.log): console output. [cfg-serve-qwen4.json](cfg-serve-qwen4.json): server config.
