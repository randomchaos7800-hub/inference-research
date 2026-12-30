# Is the bigger model worth the wait? NemoChonk 95B against Qwen4 35B, one week of real jobs

Two models run all day on one old PC: **big** is NemoChonk 95B on a Tesla P40 (2016), **Qwen4** is Qwen4 35B on a GTX 1080 Ti (2017). For seven days, 2026-12-29 to 2027-01-04, both get the same real jobs from our own work, and two other AI models grade the answers without knowing which is which.

## So far

| | Jobs | big, score | Qwen4, score | big better | Qwen4 better | Ties | big ahead by 1.0+ | big, average seconds (tok/s) | Qwen4, average seconds (tok/s) |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 2026-12-29 | 10 | 8.42 | 7.53 | 5 | 1 | 4 | 3 | 178.14 (37.25) | 83.25 (68.31) |
| 2026-12-30 | 10 | 8.47 | 7.23 | 8 | 1 | 1 | 5 | 173.8 (37.28) | 91.21 (61.73) |
| **All** | 20 | 8.44 | 7.38 | 13 | 2 | 5 | 8 | 175.97 (37.27) | 87.23 (65.02) |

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

## 2026-12-30

| Job | big | Qwen4 | Better | big, seconds | Qwen4, seconds |
|---|--:|--:|---|--:|--:|
| chipset-link-lost (driver log) | 8.16 | 6.33 | big | 101.9 | 25.3 |
| private-1 (driver log) | 7.33 | 6.5 | big | 86.1 | 20.9 |
| small-pool-wrong-answers (Strata debugging) | 9.17 | 4.67 | big | 314.2 | 86.2 |
| stale-draft-rows (Strata debugging) | 7.67 | 7.17 | big | 150.3 | 214.2 |
| private-2 (X reply draft) | 7.5 | 9.66 | Qwen4 | 45.7 | 21.2 |
| redirect-port-8080 (web config) | 10.0 | 8.83 | big | 71.0 | 88.5 |
| private-3 (game code) | 9.33 | 6.33 | big | 340.7 | 206.8 |
| slower-after-update (research) | 8.33 | 8.5 | tie | 83.8 | 49.3 |
| commits-for-two-cards (long summary) | 8.5 | 6.17 | big | 374.5 | 157.4 |
| thread-12173-summary (long summary) | 8.67 | 8.17 | big | 169.8 | 42.3 |

**Changed since day 1:** the bench driver went from nvdriver v3.6.8 to v3.6.9 at about 19:20 on 12-29. On the evening of 12-29, from about 17:28 to 18:27, big was down. That was our own mistake, not the model: we started a GPU test without choosing a card, and it ran on big's Tesla P40.

**Where the judges disagreed (2 of 10):**
- `stale-draft-rows`: Gemini preferred big, Grok preferred Qwen4 by a little. We read both. Both find the bug and a fix that should work. Both also wrongly suggest restarting between chats helps, although a fresh long chat already fails in the table. Close to a tie.
- `private-1` (driver log): Gemini preferred big, Grok preferred Qwen4. Both get the main point, that the card was stuck and needed a reboot. Qwen4 guesses at the wrong kind of driver.

**What big did better:** `small-pool-wrong-answers` was the clearest win. Big found the real race in the code. Qwen4 blamed other parts of the loop and gave a much longer patch. We ran neither fix. In `private-3` (game code) both got all the main numbers right, but Qwen4 added wrong side figures and a long section nobody asked for. In `commits-for-two-cards`, Qwen4 listed many changes that are not bug fixes or are only for two cards.

**What Qwen4 did better:** the X reply. Big wrote that the owner has never run his card at full load, which is false and was not in the task.

**Other requests during the run:** both models also serve our normal traffic. One Qwen4 request from another program made Qwen4's X reply wait about 14 of its 21.2 seconds. Our own status check sent one 1-token request to each model: big's ran between two jobs and delayed the last one (`thread-12173-summary`) by about 1 second at most, and Qwen4's ran while Qwen4 had no job. We left all times as measured.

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
