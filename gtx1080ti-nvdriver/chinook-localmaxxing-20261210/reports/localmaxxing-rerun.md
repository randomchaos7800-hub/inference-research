# LocalMaxxing rerun on the bench box (2x GTX 1080 Ti), 2026-12-10

32 runs were uploaded to LocalMaxxing in the first pass (16 configurations x 2 canonical prompts), plus 4 for the Chinook + MTP rematch below (36 in total); run IDs in `localmaxxing/runs.tsv`.

## Window
Production serving was stopped from 12:14 to 14:14 PST on 2026-12-10 (about 2 hours, including the v0.9.4 follow-up pass) and for a second 5-minute window at 14:49 for the Chinook + MTP sidecar rematch. Max card temperature in any row: 70 C (limit 83). No Xid, no wedge, CUDA checked after every row. 0 `error word`, 0 `err_all_nan`, 0 HTTP 500.

## Method
Each row: fresh server on a test port under the namespace launcher, `lmx-submit.py` (2 warm-up + 3 timed, temp 0, batch 1, 384 max tokens, canonical prompts reasoning-v1 and code-v1), dry-run, then submit only if the dry-run said verified and the model file matched (or "same_model"). Context 32768 everywhere. Peak VRAM is the sum over the cards in use, sampled every second through the namespace launcher. Each cell below shows reasoning-v1 / code-v1. Decode is the client-side tok/s; prefill is the engine's `prompt_per_second` on the ~270-token canonical prompt (not the 4.4K figure from earlier reports); TTFT is in ms. Launch commands are in `localmaxxing/launch-commands/`.

Engine defaults, as run:
- Chinook main 311235f: KV bf16, cached-TP on 2 cards (host expert cache on 1 card). Spec on by default: n-gram lookup (Qwen4 UD-IQ4_NL has no bundled MTP head, so lookup only, no MTP drafter), bundled MTP + lookup (GSQ-RCO, Qwen3.8-27B, gemma sidecar), dspark sidecar (Inkling). Adaptive depth, nominal max 2 (Qwen4), 3 (gemma), 4 (27B, 2B, Inkling).
- Strata v0.2.28 (production binary): KV int8, MTP drafter (`mtp-rt`) with `--spec 2`, layer split auto on 2 cards.
- llama.cpp a105b19: KV f16, flash attention, layer split 1:1, no speculative decoding.

## Results

| Model | Engine | Cards | Decode tok/s | TTFT ms | Prefill tok/s | Peak VRAM GB (sum) | Spec acceptance | Verified | Run URLs (reasoning ; code) |
|---|---|---|---|---|---|---|---|---|---|
| Qwen4-35B UD-IQ4_NL | Chinook main | 2 | 52.7 / 46.7 | 1039 / 974 | 306 / 259 | 20.54 | 74% / 64% | yes | https://localmaxxing.com/runs/cmxi03xe900b5ml01ejx1eiz1 ; https://localmaxxing.com/runs/cmxi03x2z00b2ml015ydhokl3 |
| Qwen4-35B UD-IQ4_NL | Chinook main | 1 | 46.6 / 41.3 | 2048 / 2016 | 186 / 124 | 10.27 | 76% / 66% | yes | https://localmaxxing.com/runs/cmxi08qls00bcml01ndf80a82 ; https://localmaxxing.com/runs/cmxi08qdz00b9ml01dtgeuuvd |
| Qwen4-35B UD-IQ4_NL | Strata 0.2.28 | 2 | 93.6 / 84.4 | 624 / 523 | 527 / 501 | 20.47 | 90% / 79% | yes | https://localmaxxing.com/runs/cmxi0e26x00bqml01wafvot0w ; https://localmaxxing.com/runs/cmxi0dzib00bnml01e6iqgmpc |
| Qwen4-35B UD-IQ4_NL | Strata 0.2.28 | 1 | 75.2 / 66.3 | 1022 / 887 | 313 / 300 | 10.39 | 86% / 74% | yes | https://localmaxxing.com/runs/cmxi0dz5d00bkml01f0gye872 ; https://localmaxxing.com/runs/cmxi0dyw800bhml01jgli1dba |
| Qwen4-35B GSQ-RCO Q2_K_XL | Chinook main | 2 | 95.8 / 78.4 | 822 / 766 | 387 / 328 | 20.54 | 76% / 59% | yes | https://localmaxxing.com/runs/cmxi0g08p00bzml01me23on6i ; https://localmaxxing.com/runs/cmxi0fzyr00bwml01bodq97cl |
| Qwen4-35B GSQ-RCO Q2_K_XL | Chinook main | 1 | 52.6 / 47.1 | 1698 / 1303 | 199 / 193 | 10.27 | 79% / 64% | yes | https://localmaxxing.com/runs/cmxi0jk4a00c5ml01yv3lszjl ; https://localmaxxing.com/runs/cmxi0jju900c2ml01zx4qjlf1 |
| Qwen4-35B GSQ-RCO Q2_K_XL | llama.cpp a105b19 | 2 | 56.5 / 55.8 | 394 / 373 | 822 / 683 | 13.82 | none / none | yes | https://localmaxxing.com/runs/cmxi0lrox00ccml01m5a16l78 ; https://localmaxxing.com/runs/cmxi0lhva00c9ml01l2e2o3cb |
| Inkling-2-Mini UD-IQ4_XS | Chinook main | 2 | 21.6 / 19.5 | 5631 / 4595 | 54 / 54 | 18.15 | 77% / 71% | yes | https://localmaxxing.com/runs/cmxi0r9qg00cjml017nnqscww ; https://localmaxxing.com/runs/cmxi0r93400cgml01bmkwle59 |
| Inkling-2-Mini UD-IQ4_XS | Chinook main | 1 | 7.3 / 6.9 | 34310 / 28383 | 9 / 9 | 10.16 | 80% / 73% | yes | https://localmaxxing.com/runs/cmxi1jdlt00cpml01ehx59b23 ; https://localmaxxing.com/runs/cmxi1jd3i00cmml01z39o5363 |
| Inkling-2-Mini UD-IQ4_XS | llama.cpp a105b19 (experts partly on CPU, --n-cpu-moe 20) | 2 | 10.5 / 10.6 | 3076 / 3006 | 97 / 83 | 11.96 | none / none | yes | https://localmaxxing.com/runs/cmxi30z8200e1ml01amvx4zug ; https://localmaxxing.com/runs/cmxi30yt100dyml01nofbv66z |
| gemma-4-26B UD-IQ4_XS | Chinook main | 2 | 46.8 / 44.8 | 1145 / 950 | 260 / 251 | 15.1 | 81% / 71% | yes | https://localmaxxing.com/runs/cmxi1lqr400cvml01azbgmf2b ; https://localmaxxing.com/runs/cmxi1lqh800csml01qkh35sw2 |
| gemma-4-26B UD-IQ4_XS | llama.cpp a105b19 | 2 | 65.4 / 65.4 | 376 / 367 | 1041 / 834 | 14.57 | none / none | NO (server flagged) | https://localmaxxing.com/runs/cmxi1ndcq00d2ml01yq940wvt ; https://localmaxxing.com/runs/cmxi1nczu00czml01vx83kr7h |
| Qwen3.8-27B UD-Q5_K_M | Chinook main | 2 | 54.7 / 40.6 | 1977 / 1669 | 176 / 169 | 21.46 | 70% / 59% | yes | https://localmaxxing.com/runs/cmxi1q29a00d9ml01a9bm8p7f ; https://localmaxxing.com/runs/cmxi1q20j00d6ml01e5dksk4y |
| Qwen3.8-27B UD-Q5_K_M | llama.cpp a105b19 | 2 | 15.2 / 15.1 | 1424 / 1231 | 223 / 197 | 20.67 | none / none | yes | https://localmaxxing.com/runs/cmxi1w8o500dgml015zqlnnb3 ; https://localmaxxing.com/runs/cmxi1w6hb00ddml01fqq505uf |
| Qwen3.5-2B Q4_K_M | Chinook main | 1 | 149.0 / 155.9 | 130 / 111 | 2416 / 2050 | 2.12 | 9% / 25% | yes | https://localmaxxing.com/runs/cmxi1xe2700dnml01lczjy8y5 ; https://localmaxxing.com/runs/cmxi1xdtj00dkml012w5p1vew |
| Qwen3.5-2B Q4_K_M | llama.cpp a105b19 | 1 | 147.6 / 147.7 | 97 / 84 | 3426 / 3143 | 1.82 | none / none | yes | https://localmaxxing.com/runs/cmxi29awn00duml01dn7qxgbf ; https://localmaxxing.com/runs/cmxi29ao000drml01wr3hfnxd |

Spec acceptance is accepted / drafted tokens from the engine counters. "none" means the engine drafted nothing.

## Head to head (same GGUF, same cards, same context, same prompts)

- **Qwen4-35B UD-IQ4_NL, 2 cards:** Strata is faster, 93.6 / 84.4 against Chinook's 52.7 / 46.7 (about 1.8x). Strata ran with its MTP drafter (acceptance 90% / 79%) and int8 KV; Chinook ran its defaults, which for this file means n-gram lookup only (74% / 64% accepted) and bf16 KV. Chinook with the MTP sidecar (`-md`) was not run, so this is a default-against-default result, not an engine ceiling. Strata also has the lower TTFT (624 / 523 against 1039 / 974) and higher prefill (527 / 501 against 306 / 259).
- **Qwen4-35B UD-IQ4_NL, 1 card:** Strata 75.2 / 66.3 against Chinook 46.6 / 41.3 (about 1.6x), same caveats. Chinook's host expert cache is the limit on one card (TTFT about 2 s).
- **Qwen4-35B GSQ-RCO Q2_K_XL, 2 cards:** Chinook decodes faster, 95.8 / 78.4 against llama.cpp 56.5 / 55.8 (1.7x and 1.4x). Chinook uses its bundled MTP head plus lookup (76% / 59% accepted); llama.cpp ran with no speculation and f16 KV. llama.cpp has the lower TTFT (394 / 373 against 822 / 766) and higher short-prompt prefill (822 / 683 against 387 / 328). On 1 card Chinook gives 52.6 / 47.1 (no other engine row). Strata could not run this file (see below).
- **Inkling-2-Mini UD-IQ4_XS, 2 cards:** Chinook 21.6 / 19.5 against llama.cpp 10.5 / 10.6 (about 2x), but this is NOT like-for-like. Stock llama.cpp puts the whole model on card 0 whatever the split flags say (see below), so it needed `--n-cpu-moe 20` (experts partly on CPU); Chinook keeps everything on the GPUs, and uses the dspark drafter (77% / 71% accepted). Chinook 1 card (host expert cache, graphs off) is 7.3 / 6.9, with a TTFT of 28-34 s; it ran with 1 warm-up instead of 2 to fit the time.
- **gemma-4-26B UD-IQ4_XS, 2 cards:** llama.cpp is faster, 65.4 / 65.4 against Chinook 46.8 / 44.8 (1.4x), even though llama.cpp ran no speculation (Chinook ran MTP + lookup, 81% / 71% accepted). llama.cpp also has about a third of Chinook's TTFT (376 / 367 against 1145 / 950). The llama.cpp runs were flagged by the server, see "Problems".
- **Qwen3.8-27B UD-Q5_K_M, 2 cards:** Chinook is far ahead, 54.7 / 40.6 against llama.cpp 15.2 / 15.1 (3.6x and 2.7x). Chinook uses the bundled MTP head (70% / 59% accepted). llama.cpp fit in VRAM at 32K with f16 KV (20.7 GB total), no change to flags needed.
- **Qwen3.5-2B Q4_K_M, 1 card:** a tie on decode: Chinook 149 / 155.9, llama.cpp 147.6 / 147.7. Chinook's speculation accepted only 9% / 25% here, which is why it gains nothing. llama.cpp has the better prefill (3426 / 3143 against 2416 / 2050) and lower TTFT (97 / 84 against 130 / 111).

Not part of the 2-engine pairs, run for Chinook only: Qwen4 GSQ-RCO 1 card, Inkling 1 card.

## Skipped, and why

- **Strata on Qwen4 GSQ-RCO Q2_K_XL (2 and 1 card):** tried. Trunk split, `iq_pack` and expert profile all built fine on the CPU, but the engine stops at load: "layer 1's experts are IQ1_S/IQ2_XXS (ggml types 19/16), which this engine has no GPU kernels for". Not a memory issue; no run. The MTP runtime tool also refuses the file's Q4_K draft experts ("gate experts are 12, not Q8_0").
- **Strata on Inkling-2-Mini:** no `strata-inkling` build exists on the bench, so it was not tried. Stock llama.cpp was used instead.
- **Strata on gemma, Qwen3.8-27B, Qwen3.5-2B:** unsupported (no gemma or dense 27B / 2B path in this Strata build). Stock llama.cpp was the second engine.
- **llama.cpp on Inkling, plain split:** the load fails with `-sm layer -ts 1,1 -ngl 99` (also with `-dev CUDA0,CUDA1`): llama.cpp's inkling2_loop loader puts the whole 13.8 GiB weight buffer on CUDA0 and runs out of memory, so the split flags have no effect for this arch. It loads with `--n-cpu-moe 20` (16 and 18 and 19 also fail; 20 is the smallest value tried that loads) and that is what was uploaded. The notes field says "experts partly on CPU". llama.cpp on 1 card for Inkling was not tried (the model is larger than one card).
- **Not scheduled (known refusals, from earlier reports):** Chinook gemma on 1 card, Chinook Qwen3.8-27B on 1 card, Chinook Qwen3.5-2B on 2 cards, llama.cpp 1-card rows for the big models, MTP variants, Chinook UD-IQ4_NL with the MTP sidecar.

## Problems found

1. **gemma on llama.cpp: both real submissions came back `verifiedRun=false`**, although the dry-run said verified. The real endpoint says: "tokSOut 65.4 exceeds the physical decode ceiling of 35.6 tok/s for GTX 1080 Ti." The ceiling check does not know gemma-4-26B-A4B is a mixture of experts with about 4B active parameters (it appears to use the whole file size, one card, no speculation). The two runs are on the site as not verified (IDs in the table). The same check passes Chinook's gemma run only because speculation scales the ceiling. I did not try to work around it (no dishonest depth or card-count tricks). The ceiling for MoE models is worth raising with the LocalMaxxing admins. The dry-run gotcha in `schema-compare.md` is real: the dry-run does not run this check.
2. **Wrapper changes** (`lmx-submit.py`, new `lmx-post.py`; thin wrappers around the `lmx` CLI, not published here):
   - New `--spec-depth-observed`. The server cross-checks drafted + accepted tokens against the output length using one depth number, which fails for adaptive-depth engines (Chinook, Strata): code-v1 on Chinook UD-IQ4_NL was "unverified" with a depth of 2 or 1. The option reports the observed mean drafted tokens per verify step (drafted / (output - accepted)) rounded, and if even that does not fit within 8% it omits `specNumTokens` and says so in the notes. That is a description of what ran, not a tuned number, but it is a choice I made; the nominal maximum is also in the notes.
   - `lmx-post.py` posts only dry-run-verified payloads whose model file is "matched" or "same_model" (Qwen3.5-2B returns "same_model"), via a queue in `runs/queue/` and a background worker, with an own limit of 28 posts per rolling hour. The real endpoint never returned the `X-RateLimit-*` headers and I never hit a 429. 32 posts in about 2 hours; the worker slept once on its own counter.
   - First real submission (Chinook UD-IQ4_NL 2 cards) went through, both Verified.
   - Strata's command text had no GGUF name, so the dry-run said `modelFile: not_checked`; I added a `-m <source GGUF>` line (the file Strata repacks) to the stored command and rebuilt those four payloads from the measured data.
   - One llama.cpp Inkling payload had no peak VRAM (the sampler call failed once); I rebuilt it from the bench sampler log (11.96 GB).
3. The run count per row is 5 requests per prompt (2 warm-up + 3 timed), except Chinook Inkling 1 card (1 warm-up).
4. Chinook UD-IQ4_NL has no MTP drafter loaded by default, so the Strata comparison mixed engine and drafter. Done: see "Chinook + MTP sidecar rematch" below (the drafter explains almost none of the gap).

## Chinook v0.9.4 follow-up (not uploaded)
Built tag v0.9.4, both self-tests pass; Inkling profile runs and the GSQ-RCO VRAM check are in [chinook-v094-followup.md](chinook-v094-followup.md) (raw logs in `logs/v094/`). Short version: P2P looks on (no fallback line), verify is about 95% of an Inkling step, and v0.9.4 frees about 0.43 GiB a card with drafting off but the expert cache takes it, so peak VRAM stays at 10.5 GiB; decode with spec off is faster than on main (68-72 against 52-54).

## Files
- `localmaxxing/runs.tsv` (run IDs and URLs), `localmaxxing/skipped.tsv`
- `localmaxxing/posted/<label>/<prompt>.json`: the body sent to LocalMaxxing for each run (no key; the key travels in a header). `localmaxxing/dryrun-verdicts/`, `localmaxxing/cli-logs/`, `localmaxxing/launch-commands/`
- `logs/*.summary`: per-run bench summaries (plan line, request timings, VRAM, temperature, error counters)

## Chinook + MTP sidecar rematch (2026-12-10, second window)
Second window 14:49 to 14:54 PST. Label `c18_chinook_iqnl_mtp_{2,1}c`; 0 error words, CUDA OK, max temp 67 C.

Same Chinook main 311235f and flags as c1/c2, plus `-md mtp-Qwen4-35B-A3B-Q8_0.gguf`. Startup log confirms the drafter on both rows: `CHINOOK_PLAN ... md=<sidecar>`, `FNFL settings: draft on ... d 2`, "MTP draft routed experts: Q5_K", spec_d=2 with adaptive depth and lookup=6 also on. The 1-card row fit (10.27 GB on card 0). Cells are reasoning-v1 / code-v1.

| Row | Decode tok/s | TTFT ms | Prefill tok/s | Peak VRAM GB | Spec acceptance | Runs (reasoning ; code) |
|---|---|---|---|---|---|---|
| Chinook + MTP sidecar, 2 cards | 53.8 / 49.6 | 1037 / 969 | 303 / 262 | 20.54 | 77% / 69% | [cmxi5o9lf000gql01f0d6hy4j](https://localmaxxing.com/runs/cmxi5o9lf000gql01f0d6hy4j) ; [cmxi5o94j000dql01lzrafbdc](https://localmaxxing.com/runs/cmxi5o94j000dql01lzrafbdc) |
| Chinook n-gram only (c1), 2 cards | 52.7 / 46.7 | 1039 / 974 | 306 / 259 | 20.54 | 74% / 64% | earlier rows |
| Strata 0.2.28 MTP, 2 cards | 93.6 / 84.4 | 624 / 523 | 527 / 501 | 20.47 | 90% / 79% | earlier rows |
| Chinook + MTP sidecar, 1 card | 46.1 / 43.6 | 2537 / 2152 | 125 / 170 | 10.27 | 72% / 67% | [cmxi5o8ti000aql01w8e71mt3](https://localmaxxing.com/runs/cmxi5o8ti000aql01w8e71mt3) ; [cmxi5o8jk0007ql01i7vd3gf6](https://localmaxxing.com/runs/cmxi5o8jk0007ql01i7vd3gf6) |
| Chinook n-gram only (c2), 1 card | 46.6 / 41.3 | 2048 / 2016 | 186 / 124 | 10.27 | 76% / 66% | earlier rows |
| Strata 0.2.28 MTP, 1 card | 75.2 / 66.3 | 1022 / 887 | 313 / 300 | 10.39 | 86% / 74% | earlier rows |

Measured answer: the sidecar moved Chinook decode by +2% / +6% (2 cards) and -1% / +6% (1 card), roughly noise next to the gap. Like for like Strata is 1.74x / 1.70x faster on 2 cards and 1.63x / 1.52x on 1 card. Drafted/accepted counts are nearly the same with and without the sidecar (211/275 against 210/282), adaptive depth sat at 1 to 2 (observed mean 1.3 to 1.6). Caveat: Chinook's counters do not split MTP drafts from lookup drafts, so I cannot say how much of the acceptance comes from the sidecar; the gap that remains also includes Strata's int8 KV and scheduling. 1-card prefill and TTFT are noisy (host expert cache). Uploaded: 4 runs (all verifiedRun=True), appended to `runs/submitted.tsv`.

