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
- **For requests with a temperature above 0** (the server default is 1.0), also `NCX_SPEC_SAMPLED=1`. See the 12-31 section below.
- Forced: add `NCX_SPEC_MTPGATE=0`. Normally the engine measures whether drafting pays and pauses it when it does not. With default settings it paused most of the time in the first answer (10 of 247 steps used a draft).

## Reading it
- With the draft file loaded but unused, speed is the same as without the file (25.3 default, 38.8 tuned). It takes 1.07 GiB, so 7,748 experts fit on the card instead of 8,239.
- **Answers are not word for word the same** with drafting on and off. They start the same and part after 25 to 124 tokens. The same happens without drafting when only the file is left out, so drafting is not the only cause. Two runs with drafting off match exactly. We read the texts and found nothing wrong, but this is not a quality test. The person on #12112 got identical text on a P6000 with the Ultra pack.
- **Drafts accepted:** 54% with tuned settings (1,060 of 1,971 drafted tokens, two runs) and 66% with default settings (452 of 688), where the engine drafts less often. From the `MTP_STATS` lines, warm-up left out. The `pred 0/0` counter in the same logs is a different one.
- The questions repeat no text. An older test of ours asked the same question five times, which can flatter drafting.
- On 2026-12-19 we reported no gain from this file on a GTX 1080 Ti. The draft model never ran in that test, because we did not know about `NCX_SPEC_MTP`.

## What a drafted step costs (worked out 2026-12-29 from the same logs)
Asked by [@joezhuo08](https://x.com/joezhuo08/status/2137954487402725883): did the two settings make the draft pass cheaper, or the check by the big model? **Our logs can't split the two.** They do give the whole step (draft plus check): reply time divided by the `cycles` count.

| | Default settings | Tuned settings |
|---|--:|--:|
| Plain step, no drafting | 40 ms | 26 ms |
| Average step with drafting forced (6 to 19% of these used no draft) | 52 ms | 35 ms |
| Drafted steps only, worked out from that | about 55 ms | about 36 ms |
| Drafted step against plain | about 1.4x | about 1.4x |
| Tokens per step, forced | 1.54 | 1.86 |
| Steps that used a draft, normal drafting | 26%, 38% | 95%, 90% |
| Tokens drafted each time, normal drafting | 1.0 | 1.5 |

- Both kinds of step got about a third cheaper, so a drafted step costs about 1.4 plain steps either way. (Corrected 2026-12-29: we first said 1.3x, from the average that still had some plain steps in it.)
- **The bigger change is how often the engine drafts.** With default settings it decided drafting rarely paid and used it on about a third of steps. With the tuned settings it drafted on more than 90%, and further ahead.
- The two settings change the big model's own math, so the check is the likelier place for the saving. We did not time it.

### Why does it draft so much more often?
Asked by [@joezhuo08](https://x.com/joezhuo08/status/2137973249287852210). From the engine's source (Strata `464a7bd`, `ncx_spec2.inc`) and the same logs.

**The rule:** the engine keeps a running average of how fast its drafted steps produce text compared with plain steps. At 1.0 or more it tries a draft on every step. Below 1.0 it stops, and tries again only every 24 steps. The average starts at exactly 1.0 and each drafted step counts for a tenth.

| Drafting forced | Default settings | Tuned settings |
|---|--:|--:|
| Tokens drafted each time | 1.0 | 1.6 |
| Extra time per drafted token, as a share of a plain step | about 0.4 | about 0.2 |
| Tokens from a drafted step | 1.7 | 1.9 |
| Gain on a drafted step | about 20% | about 40% |

- **Each extra drafted token costs about half as much with the tuned settings.** The engine picks the draft length with the most expected tokens per millisecond, so it drafts further ahead. A drafted step still costs 1.4x, but carries more tokens.
- **With default settings the margin is thin and the switch is touchy.** One missed draft gives one token for 1.4x the time, which takes the average from 1.0 to about 0.97 and turns drafting off. In the first default answer 10 of 247 steps used a draft: about one in 24, the retry rate.
- **So on defaults the engine was too careful.** Forced drafting ran at 28.0 to 31.1 tok/s, normal drafting at 24.8 to 30.5.
- What we don't know: the engine does not log its running average, so we inferred what turned drafting off from the rule and the counts. We also can't say why an extra token got cheaper. The two settings change the big model's math, which fits, but we did not time it.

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

**Without any drafts, the text does not change (11:14, nvdriver v3.6.3a).** A second control keeps the drafting code on but never lets it propose a token: tuned settings, `--spec 1 NCX_SPEC_MTP=0 NCX_SPEC_MAXT=1`. Both fresh starts match drafting off word for word in all five answers, and so does a new run with drafting off. So with the same settings and draft file, the text changed only when the engine had drafted tokens to check. The trace below narrows down where.

## Where does the text change? (13:18, nvdriver v3.6.3a)
The contributor made a build that logs every step ([`63515efea`](https://github.com/MarrasFederico/Strata/commit/63515efeafcacb710ef7f5fd86de22b5a975b42a), 8 added lines on `464a7bde8`). We compiled it for sm_61 with CUDA 12.9 and ran lookup only, tuned settings, each on a fresh start.

**In all five answers the first different word comes from an ordinary one-token step, not from a drafted one.** The last step that checked drafts ended 50 to 72 tokens earlier in four of the answers, and 2 tokens earlier in `code`.

| Lookup only | bicycle | bread | code | tides | letter |
|---|--:|--:|--:|--:|--:|
| First token that differs from drafting off | 90 | 82 | 71 | 68 | 103 |
| Steps with drafts before it | 3 | 2 | 5 | 2 | 4 |
| Last token of the latest such step | 18 | 16 | 69 | 18 | 31 |

- With `NCX_SPEC_MAXT=1` every step is one token, and all five answers match drafting off. The same build with drafting off also matches our earlier runs.
- **What it suggests:** checking several tokens at once leaves something slightly different behind, and it tips a word choice later. The steps before the change include both accepted and rejected drafts, so this run cannot say which matters.
- `bicycle` is the clean case: it is the first question after the warm-up. The later ones follow answers that had already changed.
- A large download was running on the same machine, so do not use the speeds from this run.

## Are the rejected drafts to blame? (15:19, same driver)
Not on their own. The contributor's second build ([`b89e65824`](https://github.com/MarrasFederico/Strata/commit/b89e65824fedc503cc2ae03f890fadca2006a6a2)) can shorten the third drafted step in `bicycle` and block all later ones. Same settings, one fresh start each:

| Third drafted step | Drafts checked, accepted | First token that differs from drafting off |
|---|--:|--:|
| Unchanged (`16:4`) | 4, 2 | 90 |
| Rejected drafts removed (`16:2`) | 2, 2 | none in 256 |
| No drafts (`16:0`) | none | **128** |

- **In the last row every draft the engine checked was accepted, and the text still changed.** Only the first two drafted steps were left, at tokens 11 and 13. So a step that handles several tokens at once is enough, without any rejection.
- The middle row matches drafting off with one more drafted step than the last row. So a match over 256 tokens does not prove that nothing changed inside.
- The first two drafted steps are the same as in the earlier trace in all three runs. Each first difference again comes from a one-token step.

## Is one accepted draft enough? (17:14, nvdriver v3.6.4)
**Yes.** Same build and settings, `bicycle` only, one fresh start each:

| Run | Steps with drafts | First token that differs from drafting off |
|---|--:|--:|
| Drafting off, same build | none | (reference) |
| No drafts from token 11 on (`11:0`) | none | none in 256 |
| Only the draft at token 11 (`11:1`) | 1, accepted | **238** |

- In the last row the engine checked one drafted token, accepted it, and did every later step one token at a time. The text still changed, 226 tokens after that step ended.
- The reference also matches the drafting-off run from the first trace build.
- Together with the runs above: the more drafted steps we kept, the earlier the text usually changed (238 with one, 128 with two, 90 with three), but `16:2` with three did not change it at all. These are single runs, so do not read a rule into it.
- We did not know yet which part of the engine's stored state differs. The next section answers where it starts.

## Where does the difference start? (19:19, nvdriver v3.6.6)
**Between layer 18 and layer 20.** The contributor's next build ([`b997e909e`](https://github.com/MarrasFederico/Strata/commit/b997e909e780e394d20918d7ceae1301cd748530)) prints checksums of the stored state right after token 12. `bicycle` only, one fresh start with no draft (`11:0`) and one with only the accepted draft at token 11 (`11:1`):

| State checked | `11:0` against `11:1` |
|---|---|
| Layers 0 to 18 (11 layers with stored state) | every checksum equal |
| Layers 20 to 70 (29 layers with stored state) | every checksum different |
| Final hidden row | different |

- 153 checksums per run, 111 differ. Layer 19 keeps no state of this kind, so the build prints nothing for it. The difference comes from the last step of layer 18, from layer 19, or from how layer 20 reads its input.
- The token difference came back at 238, and both runs give the same 256 tokens as the runs above on the earlier build and driver.
- A different checksum only says that at least one bit differs, not how large the difference is.

## Is it the CPU experts? (21:14, nvdriver v3.6.6)
**Yes, it goes away without them.** On this card about half the experts fit in VRAM. When a step needs one that is not there, the engine can compute it on the CPU. The contributor asked for the same pair with `NCX_SPEC_CPU=0`, which turns that off while drafting is enabled. Same build and settings, one fresh start each:

| `11:0` against `11:1` | CPU experts on (19:19) | `NCX_SPEC_CPU=0` (21:14) |
|---|--:|--:|
| State checksums that differ | 111 of 153 | **0 of 153** |
| First token that differs | 238 | **none in 256** |

- The draft at token 11 was accepted in both `11:1` runs, so the two-row step did happen.
- This points at how missing experts are handled. It does not say which part: rounding on the CPU, which experts are sent there, or when they are moved to the card.
- Turning CPU experts off also changes the text itself: against the 19:19 runs it differs from token 128 on, and the state from layer 7 on. That is a different calculation, not a sign that either text is worse.
- Speed was about the same in these single runs with next to no drafting: 256 tokens in 6.83 and 6.76 s, against 6.70 and 6.73 s.
- One prompt, one pair. Normal drafting is tested in the next section.
- Compare with `harness/compare_state.py RUN:c-11-0 RUN:c-11-1`.

## Does normal drafting keep the text if the CPU stays out of it? (23:12, nvdriver v3.6.6)
**Yes, on this prompt.** Same build. `NCX_CPU_EXPERTS=0 NCX_SPEC_CPU=0` makes the card compute every missing expert, with drafting off and on. The last row is our usual setting. `bicycle` only, one fresh start each:

| Run | tok/s | Drafted tokens accepted | First token that differs from drafting off (first row) |
|---|--:|--:|--:|
| Drafting off, no CPU experts | 37.0 | | (reference) |
| Drafting on, no CPU experts | **45.0** (+22%) | 82 of 201 | **none in 256** |
| Drafting on, CPU experts on (usual) | 49.7 | 95 of 187 | 81 |

- The first row also gives the same text as the 21:14 runs.
- Keeping the CPU out cost about 9% with drafting on (45.0 against 49.7). These are single runs of 256 tokens on one prompt, so treat the speeds as rough.
- The usual setting starts from a different calculation, so its text differing from the first row is expected. It is not a quality result.
- Not tested: other prompts, long prompts, sampling.

## Drafting only runs at temperature 0 on Pascal, unless you ask (2026-12-31)
Asked on Strata [#12379](https://github.com/Niko1221/Strata/issues/12379): the draft file loads, the log says `speculative decode on`, and the speed doesn't change. **We should have said this in the steps above: every speed on this page is at temperature 0.**

Our always-on server, same card, pack and settings (`NCX_SPEC_MTP=1`, tuned), two prompts of 250 tokens, order 0, default, default, 0:

| Request | tok/s | Drafted tokens |
|---|--:|--:|
| `temperature: 0` | 58.8, 52.6, 63.9, 54.6 | 179 to 221 each |
| No temperature sent (the server then uses 1.0) | 38.1, 37.4, 38.2, 38.4 | **0** |

- **Why:** the engine drafts a request with a temperature above 0 only if its card profile allows it, and the Pascal profile doesn't (`spec_sampled` in `ncx_arch.hpp`, the same in v0.2.47 and v0.2.48). `NCX_SPEC_SAMPLED=1` turns it on.
- **The `MTP_STATS` log line has no switch.** It appears after a reply that used the draft model, so no line means no draft was used.
- **We have not run `NCX_SPEC_SAMPLED=1` ourselves yet.** Someone else did, on a P40 with the Ultra pack ([#12112](https://github.com/Niko1221/Strata/issues/12112#issuecomment-8154931234)): at temperature 1.0 about 33 tok/s without drafting, 45 to 47 with it and `NCX_SPEC_MTPGATE=0`, and no gain without that second setting. One of their four runs gave 32.7, during a large download.
- Script: `harness/temperature_check.py`. Output: `runs/temperature-check-20261231.txt`.

## Setup
- Strata engine `strata-nemochonk` 0.1.96, `--ctx 131072 --ram-gib 30.48 --prefix-cache 0`. DMTP5 file SHA-256 `af6e03223b72cf75...`.
- Tesla P40 24 GB, PCIe Gen3 x16, nvdriver v3.6 test build with 580.178.04 userspace. Threadripper 1920X, 64 GB DDR4-2666.
- Order: off, on, on, off for default, then the same for tuned, then without the file, then forced.
- Peak 42 C and 156 W.

## Limits
- One card, Compact pack, short prompts, temperature 0. Not tested: Ultra, long prompts, sampling, two cards.
- During the test another model was loaded on a second card, and a large file was being copied off the machine. The other model answered one request, and our script paused the test for it.
- Forced drafting with default settings is one run.
