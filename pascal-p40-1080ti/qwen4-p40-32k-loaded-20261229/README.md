# Does Qwen4 35B slow down on a Tesla P40 with 32K already in the chat? 2026-12-29

[@ychahdoura asked](https://x.com/ychahdoura/status/2137915261911273570) after we posted 70 tok/s on short prompts.

**Short answer: no, not at 32K.** Replies ran at 64.5 tok/s with 32K tokens already loaded and 62.6 in an empty chat, in the same session.

| Question | Empty chat, tok/s | 32K loaded, tok/s |
|---|--:|--:|
| 1 | 43.5 | 64.4 |
| 2 | 58.7 | 64.5 |
| 3 | 62.6 | 58.1 |
| 4 | 67.1 | 64.6 |
| 5 | 64.7 | 65.3 |
| **Median** | **62.6** | **64.5** |

- The same five questions both times, 256 tokens each, temperature 0. The loaded chat holds about 32,700 tokens of Wikipedia articles (wikitext-2) before the question.
- **Don't read this as "faster when full".** The empty chat went first, and its first reply was slow (43.5), probably because the engine was still warming up. Without that one, the two are about equal.
- **Reading the 32K:** 743 tok/s the first time, so about 44 seconds of waiting. After that the engine kept 24.6K of it and re-read only the last 8.2K for each new question, about 10 seconds.
- Our 70.2 tok/s from 2026-12-27 was on another day with other questions. Today's empty-chat number is lower, so compare only within this table.

**Limits:** one session, one text, one user. Not tested beyond 32K. Drafting was on, and its hit rate (59 to 73% here) depends on the text.

**Setup:** Tesla P40 24 GB, ECC off, nvdriver v3.6.8 test build with 580.178.04 userspace. Qwen4-35B-A3B UD-IQ4_NL with MTP drafting, Strata engine 0.1.94 (CUDA 12), int8 KV, 131,072 context. Threadripper 1920X, 64 GB DDR4-2666. Script: `harness/q4_depth.py`. Log and full answers: `run/`.
