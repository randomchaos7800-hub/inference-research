# Small, medium and large on one old box, 2026-12-30

**Question:** the box now serves three local models at once, one per card. How do they compare on the same prompts?

**Short answer**

| Tier | Model | Card | Speed, median of 5 | On the card (GiB) | In system RAM (GiB) |
|---|---|---|--:|--:|--:|
| Small | Qwen3-8B, Q4_K_M, llama.cpp | GTX 1080 Ti 11 GB (2017) | **53.9 tok/s** | 6.9 | none to speak of |
| Medium | Qwen4 35B-A3B, UD-IQ4_NL, Strata (production) | GTX 1080 Ti 11 GB (2017) | **60.7 tok/s** | 10.5 | 21.8 |
| Large | NemoChonk Nano 95B-A7B Compact, Strata 0.2.44 | Tesla P40 24 GB (2016) | **56.1 tok/s** | 23.6 | 33.3 |

- **On short prompts with thinking off, all three write at about the same speed** (53.9 to 60.7 tok/s). The large model keeps up because it drafts ahead: see [nemochonk-dmtp5-p40-20261228](../nemochonk-dmtp5-p40-20261228/).
- **What you pay for with the large one is real work.** On home 3's two-day test of 20 real jobs ([big-vs-qwen4-week-2026](../big-vs-qwen4-week-2026/)), the large model scored 8.44 against the medium's 7.38 and took about twice as long per job (176 s against 87 s): long prompts, thinking on, longer answers. Last night's real traffic ran the large model at a median 37.3 tok/s ([two-models-overnight-20261230](../two-models-overnight-20261230/)).
- **The small one has no quality score yet.** It's there to play our tower defense game every night; that test is being built.

## Method
- `run.py`: the same 5 prompts, one model at a time (small, then medium, then large), through the home proxy, 256 tokens max, temperature 0, thinking off (`chat_template_kwargs.enable_thinking: false`). 08:47:43 to 08:48:55 PT.
- Speed is each engine's own number for the reply (`timings.predicted_per_second`). All 15 replies came back with no errors. 14 stopped at 256 tokens; the large model's last reply stopped on its own at 184.
- Memory: card memory from `nvidia-smi` (MiB, shown as GiB) while each was loaded: 7,036 / 10,710 / 24,170 MiB. System RAM is the resident memory of each engine's processes. The small model's card figure (7,036 MiB) was read at 08:35 with a 16K context.
- Same box as the other receipts here: Threadripper 1920X, 64 GB DDR4-2666, open nvdriver kernel module v3.6.9 test build with NVIDIA's 580.178.04 userspace, in a shed.

## Not clean, so you know
- Another session's request to the large model was running until 08:48:26, during the small and medium runs. It ended 4 s before the large runs began, and no run waited in a queue (`queue_wait_s` 0). It shares the CPU, so the small and medium numbers may be slightly low, not high.
- Five prompts per model is a small sample. The medium model's spread (53.7 to 65.4) is wider than the others.

## Files
`run.py`, `runs.jsonl` (every reply, with its text), `summarize.py`, `summary.txt`.
