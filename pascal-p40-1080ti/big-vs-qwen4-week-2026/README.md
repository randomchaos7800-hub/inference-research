# Is the bigger model worth the wait? NemoChonk 95B against Qwen4 35B, one week of real jobs

Two models run all day on one old PC: **big** is NemoChonk 95B on a Tesla P40 (2016), **Qwen4** is Qwen4 35B on a GTX 1080 Ti (2017). For seven days, 2026-12-29 to 2027-01-04, both get the same real jobs from our own work, and two other AI models grade the answers without knowing which is which.

## So far

| | Jobs | big, score | Qwen4, score | big better | Qwen4 better | Ties | big ahead by 1.0+ | big, average seconds (tok/s) | Qwen4, average seconds (tok/s) |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 2026-12-29 | 10 | 8.42 | 7.53 | 5 | 1 | 4 | 3 | 178.14 (37.25) | 83.25 (68.31) |
| **All** | 10 | 8.42 | 7.53 | 5 | 1 | 4 | 3 | 178.14 (37.25) | 83.25 (68.31) |

Scores are 1 to 10. A tie is a gap of 0.25 or less. Seconds are from sending the job to the last word, including the thinking.

## 2026-12-29

| Job | big | Qwen4 | Better | big, seconds | Qwen4, seconds |
|---|--:|--:|---|--:|--:|
| p40-slow-memclock (driver log) | 7.5 | 7.67 | tie | 132.6 | 95.0 |
| driver-build-slow-run (driver log) | 7.83 | 6.33 | big | 74.9 | 29.4 |
| two-engines-cpu-cores (Strata debugging) | 9.0 | 8.83 | tie | 333.9 | 120.9 |
| drafted-text-differs (Strata debugging) | 6.17 | 5.83 | big | 138.5 | 79.3 |
| private-1 (X reply draft) | 9.16 | 9.67 | Qwen4 | 19.1 | 9.3 |
| private-2 (game code) | 9.84 | 5.83 | big | 316.6 | 124.0 |
| private-3 (game code) | 9.34 | 6.33 | big | 238.8 | 184.5 |
| q8-faster-than-q4 (research) | 9.16 | 9.33 | tie | 89.8 | 60.9 |
| release-notes-pascal (long summary) | 8.0 | 7.5 | big | 148.1 | 81.9 |
| thread-12112-summary (long summary) | 8.16 | 8.0 | tie | 289.1 | 47.3 |

**Where the judges disagreed (2 of 10):**
- `drafted-text-differs`: Grok preferred big, Gemini preferred Qwen4. We read both. Neither is good: big's next test mostly repeats a run already described in the job, and Qwen4 treats matching checksums as proof that a layer's output matched. The score stands, but we would not call it a real win.
- `thread-12112-summary`: Grok preferred big, Gemini preferred Qwen4. Qwen4's summary covers the text problem better; big's has fewer mistakes in the numbers. It took big six times as long.

**Mistakes worth knowing:** big wrote that a Tesla P40 has HBM memory (it is GDDR5; Grok's comment calling it GDDR5X is also wrong). Qwen4 invented a browser function, `cache.putAll`, in the service worker job, and a wave that "reverses" in the game-curve job. Both misread a line in the release notes.

## How it works
- Rules, fixed before the first job ran: [`RULES.md`](RULES.md). Script: [`run.py`](run.py).
- Judges: Grok and Gemini 4 Neon. Each sees the two answers in its own random order. Where we already knew the right answer, it was written down before the models answered and given to both judges.
- Jobs marked private use unpublished code or drafts. Their scores count; the text stays out.
- Every public prompt, answer and judge comment is in the day's JSON file.

## Setup
- Threadripper 1920X, 64 GB DDR4-2666, openSUSE, nvdriver (open source driver) with 580.178.04 userspace. Both models run in Strata at the same time.
- big: NemoChonk 95B Compact with DMTP-5 drafting, `NCX_TRUNK_DP=1 NCX_EXP_I8=2 NCX_SPEC_MTP=1`. Qwen4: Qwen4 35B A3B UD-IQ4_NL with MTP drafting.
- Same settings for both: reasoning high, temperature 0.6, top_p 0.95, one fixed seed, up to 16,000 tokens, one try.

## Limits
- Two judges, both AI models, can share blind spots. About ten jobs a day is a small sample, and one try per job includes luck.
- The jobs are ours: GPU driver logs, engine debugging, game code, summaries. Your work may differ.
- One quant of each model. This compares these two setups, not the models in general.
