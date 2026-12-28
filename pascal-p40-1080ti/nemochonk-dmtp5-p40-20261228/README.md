# Does the DMTP-5 draft model speed up NemoChonk on a Tesla P40? 2026-12-28

**Question** (from Strata issue [#12112](https://github.com/Niko1221/Strata/issues/12112)): the engine leaves drafting off on Pascal. What happens when it is switched on?

**Short answer: it helps, and a lot with two other settings on.**

| NemoChonk 95B Compact, one P40, temperature 0 | Drafting off | Drafting on | Drafting forced every step |
|---|--:|--:|--:|
| Default settings | 25.1, 25.2 | 25.7, 26.9 | 29.4 |
| `NCX_TRUNK_DP=1 NCX_EXP_I8=2` | 38.0, 38.3 | **52.7, 52.7** (+38%) | 53.5, 54.2 (+41%) |

Tokens per second. Each number is one run: the median of five different questions, 256 tokens each. Several numbers in a cell are separate runs, each with a fresh start.

## How to switch it on
- Environment: `NCX_SPEC_MTP=1`
- Engine flags: `--dmtp5 NemoChonk-Nano-95B-A7B-DMTP5.strata --spec 1`
- The log must say both `DMTP-5 loaded` and `speculative decode on`.
- Forced: add `NCX_SPEC_MTPGATE=0`. Normally the engine measures whether drafting pays and pauses it when it does not. With default settings it paused most of the time in the first answer (10 of 247 steps used a draft).

## Reading it
- With the draft file loaded but unused, speed is the same as without the file (25.3 default, 38.8 tuned). It takes 1.07 GiB, so 7,748 experts fit on the card instead of 8,239.
- **Answers are not word for word the same** with drafting on and off. They start the same and part after 25 to 124 tokens. The same happens without drafting when only the file is left out, so drafting is not the only cause. Two runs with drafting off match exactly. We read the texts and found nothing wrong, but this is not a quality test. The person on #12112 got identical text on a P6000 with the Ultra pack.
- **Drafts accepted:** 54% with tuned settings (1,060 of 1,971 drafted tokens, two runs) and 66% with default settings (452 of 688), where the engine drafts less often. From the `MTP_STATS` lines, warm-up left out. The `pred 0/0` counter in the same logs is a different one.
- The questions repeat no text. An older test of ours asked the same question five times, which can flatter drafting.
- On 2026-12-19 we reported no gain from this file on a GTX 1080 Ti. The draft model never ran in that test, because we did not know about `NCX_SPEC_MTP`.

## Which kind of drafting changes the text? (09:13, nvdriver v3.6.1)
Strata drafts in two ways: by looking up repeated text, and with the draft model (MTP). A contributor on #12112 asked for a control with the draft file loaded and only lookup active: `--spec 1` with `NCX_SPEC_MTP=0`.

**The text also changes without the draft model.** First question, 256 tokens. The number is the first token that differs from the run with drafting off, counted from 0. All rows have the draft file loaded and 7,620 experts on the card.

| | Default settings | Tuned settings |
|---|--:|--:|
| Drafting off, three starts each | all identical | all identical |
| Lookup only | 90 | 90, 90 |
| Draft model on | 76, 76 | 81, 90 |
| Draft model forced | 90 | 90, 68 |

- With the draft model on and tuned settings, two fresh starts also differ from each other, at token 81 (forced: 68). The two lookup-only starts gave the same first and second answers, then parted in the last three.
- Lookup alone brings little speed here: 38.8 and 38.9 tok/s tuned against 38.3 off, and 25.3 against 25.3 default.
- Every run had a warm-up reply of up to 32 tokens before the first question.
- Production answered one request during the default lookup run, and our script paused the test for it.

**Without any drafts, the text does not change (11:14, nvdriver v3.6.3a).** A second control keeps the drafting code on but never lets it propose a token: tuned settings, `--spec 1 NCX_SPEC_MTP=0 NCX_SPEC_MAXT=1`. Both fresh starts match drafting off word for word in all five answers, and so does a new run with drafting off. So with the same settings and draft file, the text changed only when the engine had drafted tokens to check. We have not traced why.

## Setup
- Strata engine `strata-nemochonk` 0.1.96, `--ctx 131072 --ram-gib 30.48 --prefix-cache 0`. DMTP5 file SHA-256 `af6e03223b72cf75...`.
- Tesla P40 24 GB, PCIe Gen3 x16, nvdriver v3.6 test build with 580.178.04 userspace. Threadripper 1920X, 64 GB DDR4-2666.
- Order: off, on, on, off for default, then the same for tuned, then without the file, then forced.
- Peak 42 C and 156 W.

## Limits
- One card, Compact pack, short prompts, temperature 0. Not tested: Ultra, long prompts, sampling, two cards.
- During the test another model was loaded on a second card, and a large file was being copied off the machine. The other model answered one request, and our script paused the test for it.
- Forced drafting with default settings is one run.
