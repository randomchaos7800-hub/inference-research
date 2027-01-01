# Is the bigger model worth the wait? NemoChonk 95B against Qwen4 35B on 30 real jobs

**Short answer: yes, when quality matters and you can wait.** In 30 jobs the big model's answer was better 19 times, Qwen4's 5 times, and 6 were ties. Average score 8.23 against 7.43 out of 10. The big model took 187 seconds per job on average, Qwen4 79.

**We stopped after three days, not seven.** The plan was 2026-12-29 to 2027-01-04. On 01-01 the owner of the machine decided that three days had answered the question and that the cards were better used on tests other people asked for. We had seen the results when we stopped, and no stopping rule was written beforehand, so treat the exact numbers with more care than a finished week. All 30 jobs we ran are here. None were dropped.

Two models run all day on one old PC: **big** is NemoChonk 95B on a Tesla P40 (2016), **Qwen4** is Qwen4 35B on a GTX 1080 Ti (2017). Both got the same real jobs from our own work, and two other AI models graded the answers without knowing which was which.

## Result

| | Jobs | big, score | Qwen4, score | big better | Qwen4 better | Ties | big ahead by 1.0+ | big, average seconds (tok/s) | Qwen4, average seconds (tok/s) |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 2026-12-29 | 10 | 8.42 | 7.53 | 5 | 1 | 4 | 3 | 178.14 (37.25) | 83.25 (68.31) |
| 2026-12-30 | 10 | 8.47 | 7.23 | 8 | 1 | 1 | 5 | 173.8 (37.28) | 91.21 (61.73) |
| 2026-12-31 | 10 | 7.8 | 7.52 | 6 | 3 | 1 | 3 | 208.9 (37.23) | 61.94 (66.58) |
| **All** | 30 | 8.23 | 7.43 | 19 | 5 | 6 | 11 | 186.95 (37.25) | 78.8 (65.54) |

Scores are 1 to 10. A tie is a gap of 0.25 or less. Seconds are from sending the job to the last word, including the thinking.

## By kind of job

| | Jobs | big, score | Qwen4, score | big better | Qwen4 better | Ties | big, average seconds | Qwen4, average seconds |
|---|--:|--:|--:|--:|--:|--:|--:|--:|
| Game code and data | 5 | 9.1 | 6.53 | 5 | 0 | 0 | 283 | 133 |
| Driver and system logs | 6 | 7.61 | 6.58 | 5 | 0 | 1 | 143 | 59 |
| Engine debugging | 6 | 7.92 | 7.14 | 4 | 1 | 1 | 236 | 105 |
| Long summaries | 6 | 8.25 | 7.53 | 4 | 1 | 1 | 240 | 73 |
| Research and config | 4 | 8.21 | 8.54 | 1 | 1 | 2 | 95 | 58 |
| Short replies for X | 3 | 8.61 | 9.5 | 0 | 2 | 1 | 33 | 15 |

Only 3 to 6 jobs per kind, so these rows are hints, not findings.

- **Judges:** they picked opposite sides in 7 of 30 jobs. Each of those is discussed under its day.
- **Clear wins:** big was ahead by a full point or more in 11 of 30 jobs.
- **Chance:** if both were equally good, a split of 19 to 5 or more uneven would come up in less than 1 in 100 tries (sign test, ties left out, p = 0.007). That sum assumes a fixed number of jobs. We stopped after looking, so the real figure is weaker.
- **How we use it now:** Qwen4 for quick and routine work, big for code, debugging and logs where a wrong answer costs more than two extra minutes.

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

## 2026-12-31

| Job | big | Qwen4 | Better | big, seconds | Qwen4, seconds |
|---|--:|--:|---|--:|--:|
| p40-will-not-start (driver log) | 7.83 | 6.0 | big | 127.2 | 21.0 |
| oom-kills-the-big-one (system log) | 7.0 | 6.67 | big | 337.3 | 163.9 |
| chat-parking-stalls (Strata debugging) | 7.17 | 8.5 | Qwen4 | 337.5 | 92.4 |
| two-cards-slower-prompts (Strata debugging) | 8.33 | 7.83 | big | 143.4 | 34.4 |
| private-1 (X reply draft) | 9.17 | 9.17 | tie | 34.6 | 14.5 |
| private-2 (game code) | 8.5 | 8.0 | big | 333.5 | 123.2 |
| private-3 (game data) | 8.5 | 6.17 | big | 186.0 | 28.5 |
| patch-for-our-card (research) | 5.33 | 7.5 | Qwen4 | 133.6 | 34.3 |
| release-0248-for-us (long summary) | 7.83 | 8.17 | Qwen4 | 299.4 | 71.7 |
| thread-12598-summary (long summary) | 8.34 | 7.17 | big | 156.5 | 35.5 |

**Big was down overnight, before this day's run:** from 00:48:58 to 01:47:22 on 12-31 (Pacific). The machine ran out of memory and the system killed big's engine four times (00:48:58, 01:42:14, 01:43:01, 01:43:51). The cause was our own setup, not the model: a third small model on the same machine was allowed to keep up to 8 GB of old prompts in RAM, and the three together needed more than the 62 GB there is. That limit is now 1 GB. No job of this comparison ran in that hour. One request to big failed (503); none was passed on to Qwen4.

**Big was down a second time, from 04:15:52 to 05:01:38.** The whole machine froze and was power-cycled. After that the Tesla P40 did not start under nvdriver v3.6.9: no temperature reading, and CUDA could not open the card. A warm reboot did not help. The cause of the failed start was cold: at 0 °C or below nvdriver took the temperature for a missing reading and locked the card as if it were too hot ([details](https://github.com/randomchaos7800-hub/inference-research/tree/master/pascal-p40-1080ti/p40-too-cold-20261231)). The freeze itself is still unexplained. No job of this comparison ran in that time.

**Two planned stops followed:** 05:28:34 to 05:37:07 (installing the driver fix) and 05:37:20 to 05:42:10 (a cold test of it). Qwen4 was down from about 04:15 to 04:35, then for a few minutes around 04:39, 04:57 and 05:34.

**Changed since day 2: the graphics driver.** Day 3 runs on nvdriver v3.6.10, which has the fix for the cold P40. Day 1 ran on v3.6.8, day 2 on v3.6.9. The bench ran NVIDIA's own driver only from about 05:00 to 05:34 on 12-31, and no job of this comparison ran on it.

The running driver was checked by its build ID, `6c7550174c26...`, against the installed v3.6.10 file. Nothing ran on the third card during the run.

**Where the judges disagreed (3 of 10).** We read both answers:
- `oom-kills-the-big-one`: Gemini preferred Qwen4 by a little, Grok preferred big. Both do the memory math right, name the small model's server as the trigger, and explain why the big model was killed instead. Neither finds the actual cause, the server's cache of old prompts in RAM. Big guesses at a memory leak and wants to protect production completely from being killed, which is risky. Qwen4 starts with a memory limit for the small server, which is the better first step. Close to a tie.
- `private-2` (game code): Gemini preferred big, Grok preferred Qwen4 by a little. Both get every number right. Grok marked big down for a wrong counterexample, but the example is right. Qwen4's answer is three times as long.
- `release-0248-for-us`: Gemini preferred Qwen4, Grok preferred big. Qwen4 gives the only numbers that were measured on our kind of card. Big says that they exist but not what they are.

**What big did better:** `private-3` (game data). Qwen4 called levels fine although a test bot loses 35 % of its runs there. In `thread-12598-summary`, Qwen4 called a cause proven that is only a difference between two logs. In `p40-will-not-start`, Qwen4 added technical details that are not in the task. Both suggested never locking a card whose temperature can't be read, which would remove the protection.

**What big did worse:** `patch-for-our-card` is its lowest score of the day. It advised skipping the draft word list because we don't have one. That is the reason to try it, and it was the biggest gain in the write-up. It also took the other person's speed for ours. In `chat-parking-stalls` big needed 337 seconds against 92 and scored lower.

**Other requests during the run:** the two models also serve our normal traffic. A few short requests from other programs went to Qwen4. None of them delayed a job of this comparison; two of them waited for ours. Big had no other traffic.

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
