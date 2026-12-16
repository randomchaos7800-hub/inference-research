# Overnight experiment queue, cha0tikbench, 2026-12-11 to 12-12

Nothing was pushed, posted or commented. Only the bench and this home box were touched.

## Read this first: the bench is NOT serving

- **Final state: `verify.sh` does not pass (HTTP 000). Production Strata (llama-qwen4, port 8040) is down.** I did not reboot, as instructed.
- Cause, and it is mine: at about 22:30 PST I ran a debug-only instrumented build (`STRATA_EP2_CPU_AUDIT=1`, a helper that recomputed each CPU-miss expert dispatch twice from a snapshot of its inputs). The engine process (`strata-host`) segfaulted (dmesg: `segfault at 0 ip 0000000000000000 error 14`). The request returned HTTP 503 and the server exited 0.
- Every CUDA start after that fails at first use: `native embedding: cannot pin 272 MiB: CUDA-capable device(s) is/are busy or unavailable` and `PCIe probe failed`. This hit the engine started by my harness (both cards) and the production unit (card 1 only). `llama-qwen4` went to `start-limit-hit`.
- Not a kernel oops: `dev_health.sh pre` says ok, kernel taint 12288, no D-state tasks, module use count 0, no leftover processes, no Xid/NVRM lines, `MemAvailable` 47.9 GB. The card state looks wedged on the RM side, probably left behind by the crashed context.
- Actions: `bench-gpu free --resume` (serving fails), one `systemctl reset-failed` plus `bench-serve on` retry (fails), then `bench-gpu take claude "WEDGE-SUSPECTED ..."` so nothing restarts in a loop and the next agent sees why. `~/GPU_OWNER` now reads that text. **Home 1 owns the reboot decision (runbook: home 1 reboots on a wedge, test agents report).** After the reboot: `bench-gpu free`, `bench-serve on`, `bash ~/engines/verify.sh`.
- Consequence: experiments 2 and 3 were not run (rule: no next experiment unless `verify.sh` passes). Also unverified because of the wedge: the final rebuild of the fix branch (see experiment 1, "Passed / failed / not run").

## Experiment 1: EP2 nondeterminism: DONE (cause found, fix committed locally)

### What ran
- Binary: our EP2 build of `95f0e49ae` (`~/engines/strata-headfix/strata-fix`, q4_lite, sm_61), UD-IQ4_NL pack, 2 cards, `--spec 2`, int8 KV, 32K context, temperature 0, seed 1, thinking off.
- Harness: `det.py` (this directory). Per session: fresh server start, 1 warm-up, then 5 repeats of 3 prompts, 384 new tokens each. Prompts: prose (essay about 300 words), code (Python LRU cache module with tests), count (numbered list of 60 primes with remarks). "Unique outputs" below is the number of distinct SHA-256 of the full 384-token text out of 5 repeats. Raw text, timings and engine logs for all sessions: `e1/` (`result-*.json`, `engine-*.log`, `server-*.log`, `cfg-*.json`), summary `e1/summary-table.md`, queue logs `q*.log`.
- Temps stayed at 66 to 72 C (read between sessions); no Xid/NVRM in any session before the audit crash.

### Reproduction (default settings, 1 session each, 5 repeats x 3 prompts)
| arm | unique outputs of 5 (prose / code / count) |
|---|---|
| layer split, MTP off | 5 / 5 / 5 |
| layer split, MTP on | 5 / 5 / 5 |
| EP2, MTP off | 5 / 5 / 5 |
| EP2, MTP on | 5 / 5 / 5 |

So on our box EP2 is nondeterministic, and so is the default layer split: the tester's "layer split matched 9/9" does not reproduce here with defaults. It reproduces only with `--deterministic` (layer split, `STRATA_DETERMINISTIC=1`, MTP off: 1 / 1 / 1, 15 of 15 requests). That is the documented behaviour (`docs/DETERMINISTIC.md`): the default is timing-dependent by design, and the layer split has a `--deterministic` mode that EP2 did not honor. I cannot tell from here what the tester's layer-split configuration was.

### Bisect (EP2, MTP off unless noted; "1" means all 5 repeats identical)
| switch | unique of 5 | reading |
|---|---|---|
| `STRATA_EP2_HOST_MBOX=1` (host mailbox instead of P2P allreduce) | 5 / 5 / 5 | allreduce transport is not the cause |
| `STRATA_DETERMINISTIC=1` on the PR binary | 5 / 5 / 5 | the existing mode does not cover EP2 |
| `STRATA_EP2_ADAPT=0` alone (adaptive placement off) | 5 / 4 / 5 | necessary, not sufficient |
| `STRATA_EP2_CARD_COST=1,1` alone | 5 / 5 / 5 | not sufficient alone |
| adapt on + `STRATA_SPEC_FIXED=1` + `STRATA_PREFILL_CPU_SHARE=0` | 5 / 5 / 5 | adaptive swaps alone defeat the other two |
| `ADAPT=0` + `SPEC_FIXED=1` | 5 / 5 / 5 | the prompt CPU share also matters |
| `ADAPT=0` + `PREFILL_CPU_SHARE=0` | 2 / 1 / 3 | much better; window sizes still move things |
| `ADAPT=0` + `SPEC_FIXED=1` + `PREFILL_CPU_SHARE=0`, 3 starts | 1/2/2, 2/2/2, 1/1/1 | within a start only the first request differs; the stable answer differs across starts |
| `ADAPT=0` + `PREFILL_CPU_SHARE=0` + `--suffix-draft 0`, 3 starts | 1/1/1 in each start, but the three starts differ from each other | the speed probe (below) |
| same + `STRATA_EP2_CARD_COST=1,1`, 3 starts | **1 / 1 / 1 in every start and the same three hashes in all 3 starts (45 of 45 requests, P2P allreduce)** | deterministic |
| MTP on, `ADAPT=0` + `PREFILL_CPU_SHARE=0` + `CARD_COST=1,1` + `SPEC_FIXED=1`, 3 starts | 1/2/3 in each start, same pattern in all 3 starts; with `--suffix-draft 0`: 1/1/1 | MTP is repeatable too once the same switches and the suffix drafter are off |

### Causes, with evidence
1. **Adaptive expert swaps (`STRATA_EP2_ADAPT`).** A swap lands when its copy finishes, so which experts sit on a card and which run on the CPU follows timing, and the CPU and the card round differently. Disabling it is necessary for any determinism (every arm with adapt on stayed at 5 unique).
2. **Prompt CPU share and the draft policy's window sizes.** Both are timing-dependent items that `--deterministic` already fixes for the layer split (`STRATA_PREFILL_CPU_SHARE=0`, `STRATA_SPEC_FIXED=1`).
3. **Startup card-speed probe.** It measures `cost=1.01,1.00` or `1.02,1.00` depending on the start (target hits 49.5 to 49.8 % on card 0). A different split of experts between the cards changes the summation grouping (each card sums its own experts, then the two partial sums are added), so the last digits differ. Expert counts per card were identical across starts (4853 / 5098), so it is which experts, not how many. Forcing `STRATA_EP2_CARD_COST=1,1` removes the cross-start difference.
4. **Suffix drafter state (not a race).** With the suffix drafter on (default), the first requests of a fresh process differ from later identical requests, because the draft windows depend on earlier requests in the same process. It is repeatable (same pattern in every start), but "same prompt gives the same answer" is false for the first request. `--suffix-draft 0` removes it.
5. **Not causes:** P2P allreduce versus host mailbox, and `ep2_moe_combine_allreduce_kernel`. The kernel has no float atomics: each rank sums its hit experts in fixed j order and the two ranks add partials with a commutative final add. The fixed-switch run is byte-identical over 45 requests and 3 restarts on that kernel with P2P.

### Fix: local branch `ep2-determinism` in `/home/dino/work/strata-2card`, commit `89572334e` on `95f0e49ae` (no AI attribution lines, not pushed)
- `--deterministic` / `STRATA_DETERMINISTIC=1` now also starts EP2 with adapt off (`ep2_adapt_enabled_of` takes a `deterministic` argument; `STRATA_EP2_ADAPT=1` still wins) and equal card costs instead of the probe (`STRATA_EP2_CARD_COST` still wins). The flag form (`--deterministic`) now exports `STRATA_DETERMINISTIC=1` so EP2 sees it.
- `docs/DETERMINISTIC.md` gains an EP2 section, including the `--suffix-draft 0` caveat. Unit cases added to `ep2_policy_test` (passes).
- Diff: 5 files, +45/-4 against `95f0e49ae`.
- Verified on the bench with `strata-det` (the fix plus the debug helper, inert without its variable): `STRATA_DETERMINISTIC=1` alone gives the same hashes in 3 starts (MTP off: 1/2/2 where the first request differs; MTP on: 1/2/3 in 2 starts); adding `--suffix-draft 0` gives 1/1/1 in 2 starts for MTP off and MTP on, and the MTP-off hashes equal the manually forced-switch run above. The flag form alone gave the same result as the variable.
- **Decode speed within noise.** EP2, MTP on, 3 prompts x 5 repeats per session, 3 interleaved rounds (default, deterministic, deterministic + `--suffix-draft 0`): median 113.6 tok/s default (session medians 122.2 / 112.7 / 114.6), 115.3 deterministic (115.5 / 115.3 / 114.8), 120.7 deterministic with suffix drafter off (120.8 / 121.4 / 119.1). Run ranges: default 98 to 137, deterministic 101 to 124. Nothing slower. The suffix-off arm is a little faster on these prompts, which have nothing to copy from, so that will not hold for edit and rewrite work.

### Passed / failed / not run
- Passed: reproduction, bisect, root causes, fix, determinism check, speed check (on the pre-final binary).
- Failed: the debug audit (`STRATA_EP2_CPU_AUDIT`) crashed the engine and wedged the bench (above). Before the crash it reported `repeats_differ=1` on every CPU dispatch, which I take as a bug in my helper (probably it feeds non-engine memory to the dispatch), not as evidence about the CPU kernel. CPU repeatability is instead shown by the 45-of-45 byte-identical run, in which CPU misses were active (union 9951 of 10240, so about 3 % of expert slots are CPU computed).
- The helper was removed before the commit. I rebuilt (`EXIT 0`, `ep2_policy_test: ok`, binary `~/engines/strata-headfix/strata-det2`) but **could not run it on the GPUs** because the bench was already wedged. The speed and determinism numbers above are from `strata-det`, which differs only by the inert helper. After the reboot, re-run `queue10.txt` (`F0sfx0`, `F1sfx0`, `F0`) with `EXE=.../strata-det2`.
- Not run: the repo's `tools/check` suite (only `ep2_policy_test` was run here), other geometries and non-NVIDIA backends, more than 5 repeats per start, outputs longer than 384 tokens.

## Experiment 2: prefill pipeline then EP2 decode: NOT RUN (bench wedged)

Nothing was measured: no 4K or 16K prefill numbers under layer split or EP2, no GPU1 utilization during EP2 prefill, no `STRATA_PREFILL_TIMING` data.

What exists, from existing logs and earlier runs (not measured tonight, not interleaved):
- EP2 startup line (this run, UD-IQ4_NL, MTP on): `released 250 1-card native dense matrices on CUDA0 (payload 1423.8 MiB, VRAM freed 1692 MiB)`. Retaining them costs about 1.65 GiB of card-0 VRAM. At card 0's cache density (7310 MiB for 4301 slots, about 1.70 MiB per slot) that is about 990 expert slots, around 10 % of the 10,240 routed experts. The EP2 union is 9397 of 10240 with MTP and 9951 without, so retention would push roughly 1000 more experts to the CPU path. This is an estimate, not a measurement.
- Earlier layer-split prefill (`/home/dino/work/strata-2card-report.md`): 4.4K prompt about 929 to 939 tok/s on 2 cards against 782 to 808 on 1 card; 128K about 1,368 tok/s.
- Prepared, untested: `pf.py` (fresh-prompt prefill client with per-card power, clock and temperature sampling as a utilization proxy, since `nvidia-smi dmon` does not work on nvidia_rs), `queue7.txt` (interleaved layer split, EP2 and EP2 with `STRATA_EP2_KEEP_NATIVE=1`, 3 rounds, `STRATA_PREFILL_TIMING=1`), `queue8.txt` (decode with and without `KEEP_NATIVE`). `STRATA_EP2_KEEP_NATIVE=1` is the existing switch that retains the dense matrices, so it would measure the VRAM and speed cost directly.
- Handoff needs, from reading logs and code (not tested): EP2 prefill runs on card 0 only (log: "the prompt path borrows 1066 CUDA0 cache slots (1.89 GiB)"); decode needs KV and recurrent state in the EP2 split-KV layout (`ep2_kv` on both cards, GDN state tiled 8K/16V), so a prefill split across cards would have to write its KV and GDN state in that layout or copy it over P2P afterwards; the 1-card dense matrices a prefill on card 1 would need are the same 1692 MiB that EP2 frees. No numbers beyond the VRAM figure.

## Experiment 3: IQ3_XXS versus UD-IQ4_NL real-task A/B: NOT RUN (bench wedged)

Nothing measured. Prepared in `e3/`, scorer tested on the home side only:
- `mk_tasks.py` builds `tasks.json`: 20 tasks. 7 code with hidden tests (ipv4, roman, intervals, lcs, duration, flatten, toposort), 7 math with exact integer answers computed in Python (coin change 292, digit sum of 2^100 = 115, lcm(1..20), count35 = 2000, trailing zeros of 250! = 62, trains 336, 7^2024 mod 13 = 3), 6 needle summaries (1.5K to 12K token prompts built from public repo docs with 1 or 2 invented facts each).
- `score.py` runs the code against the hidden tests (`python3 -I`, 15 s timeout), parses `ANSWER:` lines, checks needle strings. Sanity-checked on 4 hand-written answers.
- `e3_run.py` launches like production (card 1 only, `serve.server` from `~/engines/strata/terminal`, `build-q4lite/strata`, MTP on, 32K context). Not run on the bench. Known risk: production is v0.2.28, and the 8738 test found that older base lacked some decode formats for IQ3_XXS, so the production binary may not decode the IQ3_XXS pack; `~/engines/strata/build-iq3xxs/strata` (what `cfg-iq-xxs1.json` points at) is the alternative.
- Planned design: 3 interleaved rounds of IQ4_NL and IQ3_XXS.

## Needs a decision

1. **Bench is down.** Home 1 decides on the reboot and should look at the `strata-host` segfault at about 22:30 PST. Then `bench-gpu free`, `bench-serve on`, `verify.sh`. Until then `~/GPU_OWNER` holds the WEDGE note.
2. Whether `--deterministic` should also turn the suffix drafter off (or reset it per request). Measured: no speed loss on non-repetitive prompts, expected loss on rewrite and edit work.
3. Whether the fix goes into PR #9420 or a follow-up. It is its own commit, so either works. Note `ep2-draft` here is still at `3e55be91d`, and `95f0e49ae` is `ep2-headsplit-fix`. The main checkout `/home/dino/work/strata-2card` is now on branch `ep2-determinism` (it was on `ep2-headsplit-fix`).
4. After the reboot, run experiments 2 and 3 (queues and clients are ready) and the `strata-det2` determinism check.

## Files
- `/home/dino/work/overnight-2026-12-12/e1/` raw data for experiment 1, `e1/summary-table.md`
- `det.py`, `pf.py`, `q1.sh`, `q_pf.sh`, `queue1.txt` to `queue10.txt`, `q1.log` to `q9.log`, `analyze_e1.py`
- `e3/` task set, scorer, runner
- Bench copies: `~/engines/overnight/`; binaries `~/engines/strata-headfix/strata-fix` (PR build), `strata-det`, `strata-det2`
- Code: branch `ep2-determinism`, commit `89572334e`, in `/home/dino/work/strata-2card`

---
# Update after the 22:37 reboot (Home 1 rebooted; bench healthy). All of the below ran with GPU_OWNER held and released one experiment at a time. Final state: `bench-gpu free --resume`, `verify.sh` HTTP 200, `~/GPU_OWNER` = "serving qwen4 on strata (card 1, port 8040)" (23:32). No wedge, no Xid/NVRM in any session. No debug/audit build was run.

## Experiment 1 re-verification on the FINAL commit 89572334e: PASSED
Binary `strata-det2` (built from the final tree on the bench; its `ep2_decode.cpp` is byte-identical to the commit's, no `CPU_AUDIT` code). `--deterministic` (`STRATA_DETERMINISTIC=1`) + `--suffix-draft 0`, 3 fresh starts x 3 prompts x 5 repeats, MTP off and on:
- All 6 sessions: 1 / 1 / 1 distinct outputs of 5. Across the 3 starts the hashes are identical (MTP off: prose abadf3, code b531a8, count 2c76f0; MTP on: prose 7e539a, code a35cda, count cd778c). 45 of 45 requests per MTP setting identical. These equal the pre-final-binary hashes, so the audit helper removal changed nothing.
- Control with the final binary, no determinism switches (3 sessions): 5 / 5 / 5 (one session code 3 of 5). The PR binary `95f0e49ae` default: 5 / 5 / 5 in all 3 sessions.
- Decode speed, EP2, MTP on, 3 prompts x 5 repeats per session, 3 interleaved rounds (base, final deterministic, final default); run-level median and range, session medians in brackets:
  | arm | median tok/s | range | sessions |
  |---|---|---|---|
  | 95f0e49ae default | 114.1 | 94.4 to 126.7 | 122.3 / 116.5 / 112.5 |
  | final, `--deterministic` + `--suffix-draft 0` | 120.0 | 100.9 to 123.5 | 120.0 / 120.0 / 120.0 |
  | final, defaults | 119.7 | 101.1 to 126.9 | 122.3 / 119.7 / 116.2 |
  Within noise (default arms differ by 5 tok/s between binaries only through run spread); deterministic mode is not slower. Same caveat as before: the suffix-draft-off gain is on non-repetitive prompts.
- Data: `e1/result-V*_s*.json`, `e1/result-W_*.json`, `q11.log`, `queue11.txt`.

## Experiment 2: prefill then EP2 decode, feasibility: MEASURED
Setup: PR build `95f0e49ae`, UD-IQ4_NL, MTP on, 32K context, `STRATA_PREFILL_TIMING=1`, fresh prompts with a unique 8-char tag (cache_n = 0). Interleaved rounds: layer split (L), EP2 (E), EP2 with `STRATA_EP2_KEEP_NATIVE=1` (EK; 2 rounds), 3 rounds for L and E, one warm-up discarded, 2 prompts per length per session (6 runs per arm and length; EK 4). Power and clock sampled every 0.2 s per card as the utilization proxy (`nvidia-smi dmon` is unavailable on nvidia_rs). Data: `e2/result-P_*.json`, `e2/engine-P_*.log`, `q7.log`.

| arm | 4.4K prefill tok/s median (range) | 17.4K prefill tok/s median (range) | mean card power during prefill, card 0 / card 1 (W) | SM clock card 0 / card 1 (MHz, 4.4K) |
|---|---|---|---|---|
| layer split (2 cards) | 867.0 (860.1 to 873.3) | 1341.0 (1338.5 to 1345.9) | 4.4K: 178 / 172; 17.4K: 217 / 201 | 1801 / 1858 |
| EP2 | 716.5 (714.2 to 718.9) | 833.0 (830.5 to 838.1) | 4.4K: 219 / 133; 17.4K: 235 / 131 | 1752 / 1987 |
| EP2 + KEEP_NATIVE | 702.7 (700.0 to 708.2) | 826.0 (823.9 to 829.9) | 4.4K: 221 / 130; 17.4K: 237 / 130 | 1750 / 1987 |

- **EP2 prefill is slower than the layer split: -17% at 4.4K, -38% at 17.4K.** Layer split uses both cards for prefill; EP2 prefill runs on card 0 alone (engine log: the prompt path borrows 1066 CUDA0 cache slots, 1.89 GiB), with card 0's streaming of missing experts shown as `wait copy` 9% of the 4.4K timeline (505 ms of 5624 ms).
- **Card 1 during EP2 prefill is idle:** mean power 131 to 133 W, against an idle reading of 127 to 132 W taken before the first request, versus 172 to 201 W when it works in the layer split. Card 0 draws 219 to 235 W. So a prefill that pipelines layers onto card 1, then hands off to EP2 decode, has all of card 1's compute free; the layer split's 17.4K number (1341 tok/s) is the upper bound for what two-card prefill gets today on this box (+61% over EP2's prefill).
- **Cost of retaining the 1-card dense matrices (`KEEP_NATIVE=1`, measured):** card 0 `pre` rises 2338 to 4030 MiB (+1692 MiB, matching the "VRAM freed 1692 MiB" line); card 0 expert slots fall 4301 to 3305 (-996, -23%); the union of resident experts falls 9397 to 8401 of 10240 (91.8% to 82.0%). Prefill speed with retention is within 2% of EP2 (no gain, since EP2's own prefill path does not use them), decode with retention (MTP on, 3 interleaved rounds, 3 prompts x 5): median 112.8 tok/s against 115.8 dropped (session medians 110.1 / 115.2 / 114.9 against 113.4 / 122.7 / 117.5), a loss of about 3%, within the spread but consistently lower.
- **What a prefill-split to EP2-decode handoff needs (from the numbers plus the code layout; not implemented):**
  1. Prefill across both cards in layer-split form (needs the 1-card dense weights of the layers a card runs: card 0 layers 0 to 20, card 1 layers 21 to 39 in the layer-split log, roughly 2.1 GiB of dense weights in all, well under the 1692 MiB-per-card retention bill for the layers that stay on one card), then
  2. convert the state: EP2 decode keeps KV split across cards (`ep2_kv`, 165 MiB on card 0 and 213 MiB on card 1 at 32K) and GDN state tiled 8K/16V per card, whereas layer-split prefill leaves each layer's KV and GDN state on the card that ran it. The handoff is a P2P copy of the state that does not match EP2's split: bounded by KV + GDN state sizes of a few hundred MiB at 32K (state 197 / 245 MiB per card in the EP2 VRAM line), i.e. tens of milliseconds at the 6.7 GB/s link, small against prefill time (4 s at 17K).
  3. Expert residency: prefill borrows cache slots (1.89 GiB on card 0 in EP2); in the layer split the experts follow the layers, so EP2's union placement has to be rebuilt or kept as the prefill's staging area.
  4. Net: at 17.4K, EP2 prefill 20.9 s versus layer-split prefill 13.0 s; a pipelined handoff could save about 8 s of prefill per 17K prompt and costs nothing in decode, but the expert/dense VRAM budget is the open problem: keeping the 1-card dense matrices costs 1692 MiB on card 0 and about -3% decode.
- Not measured: a real handoff, 128K prompts, cold-start variants, utilization from a hardware counter rather than power.

## Experiment 3: IQ3_XXS vs UD-IQ4_NL, 20 tasks, 1 card: MEASURED (ceiling effect)
- **The IQ3_XXS pack does not load on the production build** (`build-q4lite` v0.2.28: "layer 1's experts are ?/IQ2_XXS (ggml types 29/16), which this engine has no GPU kernels for"). As instructed, **BOTH arms use the 8738 base build A** (`7f7dda380`, `~/engines/strata-pr/t8738/A/build-q4lite/strata`, its own `terminal`), so the comparison is fair. It is therefore not the exact production binary for the IQ4_NL arm.
- Setup: card 1 only (as production), 32K context, int8 KV, `--spec 2`, MTP on, `--expert-cache auto`, temperature 0, seed 1, thinking off; each server freshly started, 1 warm-up; 20 tasks per session; 3 interleaved rounds (iq4, iq3, iq4, iq3, iq4, iq3). Tasks and scorer in `e3/` (7 code with hidden tests run in a temp dir with a 15 s timeout; 7 math with exact integer answers; 6 needle summaries with 1.5K to 12K token prompts). Raw responses `e3/raw/resp-*.jsonl`, scores `e3/scores-final.json`.

| model | round 1 | round 2 | round 3 | total of 60 | code | math | needle |
|---|---|---|---|---|---|---|---|
| UD-IQ4_NL | 20 | 19 | 20 | 59 | 21/21 | 20/21 | 18/18 |
| GSQ-RCO IQ3_XXS | 20 | 19 | 20 | 59 | 21/21 | 20/21 | 18/18 |

- Per-task differences: `math_digitsum` IQ4 3/3, IQ3 2/3; `math_powmod` IQ4 2/3, IQ3 3/3. Everything else identical (same 3 of 3). Round-to-round variation is MTP drafting noise; both arms lost one math answer in round 2.
- Speed (task runs, pooled): decode median 79.7 tok/s (IQ4_NL) against 86.1 (IQ3_XXS), +8%; prefill on the needle prompts median 875 tok/s (IQ4_NL) against 604 (IQ3_XXS), -31%. Each is the median over the task runs of 3 rounds, not a controlled speed benchmark (prompts differ in size).
- **Conclusion: no measurable quality difference on this task set.** The set is too easy to separate them (both ~98% and 100% on code and needles), so it cannot show a small quality loss from the 3-bit quant; it only shows no gross failure at these tasks. Harder or longer-reasoning tasks (or logit-level KL against the IQ4 arm) would be needed to rank them. Speed favours IQ3_XXS on decode and IQ4_NL on prefill here, on an older engine build for both.
- Not run: production binary for IQ4_NL, thinking mode, tasks over 12K tokens, more than 20 tasks.

## Decisions still open
1. Whether `--deterministic` should force the suffix drafter off (unchanged from above).
2. Whether to pursue the prefill-split handoff: the measured gap is large (EP2 prefill -17% at 4.4K, -38% at 17.4K versus the layer split), card 1 is idle during EP2 prefill, and the open cost is the 1692 MiB / -3% decode of retaining dense weights.
3. The IQ3_XXS vs IQ4_NL decision needs a harder test; this set shows parity only.
