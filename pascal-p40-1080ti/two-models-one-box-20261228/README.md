# Two models on one old box: Qwen4 35B on a GTX 1080 Ti, NemoChonk 95B on a Tesla P40

2026-12-28. Both models stay loaded and answer at the same time from one PC.

**Box:** Threadripper 1920X (12 cores), 64 GB DDR4-2666, no swap. GTX 1080 Ti 11 GB and Tesla P40 24 GB on the open nvdriver kernel module v3.6.5 with NVIDIA's 580.178.04 userspace. A second 1080 Ti sat idle.

| | Qwen4 35B-A3B | NemoChonk Nano 95B-A7B |
|---|---|---|
| Card | GTX 1080 Ti | Tesla P40 |
| File | Unsloth UD-IQ4_NL | Compact pack + DMTP-5 draft model |
| Engine | Strata (our production build) | Strata 0.2.44 server, engine 0.1.96 |
| Context | 131,072 | 131,072 |
| Settings | `--spec 2`, int8 KV | `NCX_TRUNK_DP=1 NCX_EXP_I8=2 NCX_SPEC_MTP=1 --spec 1` ([config](cfg-serve-big.json)) |

## Does the second model slow the first one down?

A little: about 4%. Same prompt, 500 tokens, temperature 0, three alternating rounds with two runs each.

| | Qwen4 tok/s (each run) | Mean |
|---|---|---|
| 95B loaded, idle | 67.5, 67.2, 67.5, 70.4, 68.6, 71.2 | 68.7 |
| 95B answering at the same time | 66.7, 63.8, 67.9, 65.5, 66.6, 66.2 | 66.1 |

Before the 95B was loaded, Qwen4 ran at 65.4 to 70.4 tok/s, with prompts of about 10,400 tokens read at about 910 tok/s. With both busy it read them at 902 and 906.

| 95B | Alone | Both busy |
|---|---|---|
| 700 tokens, short prompt | 55.5 tok/s | 54.2, 54.5 |
| 700 tokens after a 7,765-token prompt | 54.0 | 52.7, 53.9 |
| Reading that prompt | 301 tok/s | 297, 299 |

(Prompt speeds are prompt tokens divided by the time to the first token.)

**Slow at first:** Qwen4's first two short runs were slow twice, 47.2 and 50.6 tok/s soon after the 95B was first loaded, and 45.0 and 52.8 after the reboot below. By the third run it was back to normal (63.5 and 68.2). We did not look for the cause.

**Correction, same evening:** every speed above was measured at temperature 0. With normal sampling (temperature 0.6, top_p 0.95) and reasoning on, the 95B wrote at 35 to 37 tok/s in two answers, because fewer of its drafted tokens are kept. Qwen4 ran at about 65 in the same test. For everyday use, expect about 37, not 55.

## Memory and heat

Three minutes of both working: the 95B writing without a break, Qwen4 reading six new 25,000-token prompts.

| | |
|---|---|
| RAM available with only Qwen4 loaded | about 40 GB |
| RAM available with both loaded | about 7 GB |
| Lowest during the test | 6.5 GB, still falling slowly as Qwen4 stored conversations |
| P40 | peak 52 C, 160 W, mean 147 W |
| 1080 Ti | peak 69 C, 252 W |
| Driver errors | none |

- 64 GB is just enough. With no swap, the 95B is set to be stopped first if memory ever runs out.
- **Idle cost:** with the 95B loaded and doing nothing, the P40 stays at P0 and draws 51 W. With it stopped the card draws 16 W. NVIDIA's own driver read 46 to 54 W in short pauses with a model loaded, so this is not special to nvdriver.
- Stopping the 95B takes 8 seconds and starting it takes 51. Qwen4 keeps answering during both.

## Does the 95B answer correctly?

A small check only: two lookups in a 2,900-token list, a time sum, 17 x 23 and a capital city were all right, and a tool call came back well formed. The second lookup reused 2,910 of 2,921 prompt tokens and took 0.6 s.

## After a reboot

The PC was rebooted once, with a newer driver build (v3.6.6) installed at the same time, and nothing was started by hand. Qwen4 answered 43 seconds after boot and the 95B after 105. With both busy, Qwen4 then ran at 66.4 to 72.8 tok/s and the 95B at 52.2 to 55.1. No driver errors.

## Not tested yet

- Several hours of steady load.
- Whether the 95B is better than Qwen4 on hard work. That comparison runs over the next week.

Files: [`loadtest.py`](loadtest.py), [`soak-monitor.txt`](soak-monitor.txt) (time, MB available, 1080 Ti C and W, P40 C and W).
