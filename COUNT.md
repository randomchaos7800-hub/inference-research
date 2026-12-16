# How "215+ benchmark runs" is counted

The public claim is **215+ raw benchmark runs as of 2026-06-27** — a floor, frozen at the
date it was first published. The current countable total from the table below is
**1,152 runs (as of 2026-12-10)**: 491 from the tower era (counted 2026-07-09, after the
April–May campaign archive was consolidated onto this branch), 410 from the two programs
added on 2026-12-06, and 251 from the Chinook and LocalMaxxing program added on 2026-12-10. Here is what the count includes and how to audit it from this repo alone:

| Source | What a "run" is | Rows/entries |
|---|---|---|
| [tower/campaigns-2026-04-05/](tower/campaigns-2026-04-05/) TSVs | One autoresearch iteration = one served-model config benchmarked | 268 data rows |
| [tower/frank/](tower/frank/) TSVs | Same (Frank workflow sweeps) | 113 rows |
| [tower/ornith/](tower/ornith/) suite JSONs | One timed generation run per entry | 41 |
| [tower/lucebox/](tower/lucebox/) JSONs | One controlled run per entry | 67 |
| [tower/genesis/warm-20260708.json](tower/genesis/warm-20260708.json) | Live warm verification runs | 2 |
| **Tower era subtotal** | | **491** |
| [gtx1080ti-nvdriver/llama-bench/results.tsv](gtx1080ti-nvdriver/llama-bench/results.tsv) | One `llama bench` invocation that printed a result (each is 3 repetitions; 49 distinct files) | 49 |
| [gtx1080ti-nvdriver/qwen4/summary.tsv](gtx1080ti-nvdriver/qwen4/summary.tsv) | One timed llama-server request (rows with status `ok`) | 290 |
| [gtx1080ti-nvdriver/qwen4/haystack/](gtx1080ti-nvdriver/qwen4/haystack/stdout-20261205.txt) | One long-context request | 2 |
| [gtx1080ti-nvdriver/thermal-power/](gtx1080ti-nvdriver/thermal-power/) `*-server.log` | One timed generation under each driver (6 + 6 + 1 + 1) | 14 |
| [p14-krackan/2026-12-04-qwen4/raw/speed.jsonl](p14-krackan/2026-12-04-qwen4/raw/speed.jsonl) | One timed request with `valid: true` | 55 |
| **December 2026 subtotal (to 12-06)** | | **410** |
| [gtx1080ti-nvdriver/chinook-localmaxxing-20261210/logs/](gtx1080ti-nvdriver/chinook-localmaxxing-20261210/logs/) `*.summary` | One timed request that returned timings (`short runN:` / `long runN:` lines; 35 server launches) | 215 |
| [gtx1080ti-nvdriver/chinook-localmaxxing-20261210/localmaxxing/runs.tsv](gtx1080ti-nvdriver/chinook-localmaxxing-20261210/localmaxxing/runs.tsv) | One LocalMaxxing upload (2 warm-up + 3 timed requests, median; 34 verified, 2 flagged by the server) | 36 |
| **Chinook / LocalMaxxing subtotal (12-09/10)** | | **251** |

Notes on honest counting:

- **Runs that produced no number are not counted.** The 1080 Ti program has 6 `llama bench`
  invocations that hung and 29 server launches that failed to load; they are in the same
  TSVs, marked, and excluded from the totals above. Driver-timing logs
  (`gtx1080ti-nvdriver/ctx-create/`, 84 runs) and the cuDNN and airflow tests are not
  inference benchmark runs and are not counted either.
- **The Chinook / LocalMaxxing counts do not overlap.** The 215 are the bench requests in the `.summary` files; the 36 uploads are separate server launches whose 5 requests each are not in those files. 4 requests that timed out (Inkling, one card, long prompt) produced no number and are excluded, as are the 6 Chinook launches that were refused or failed to load and the 2 Strata GSQ-RCO load attempts that failed (`t_gsq_strata_*`). The profile output in `logs/v094/` repeats lines already counted from the `f094_*` summaries and is not counted again.
- **Not yet in this table:** the 2026-12-07/08 two-card and Strata programs ([twocard-27b-speed-20261207/](gtx1080ti-nvdriver/twocard-27b-speed-20261207/), [qwen4/strata-quality-20261207/](gtx1080ti-nvdriver/qwen4/strata-quality-20261207/)), the 2026-12-10 Strata gfx1152 and 2026-12-11 Strata kernels reports, which have no raw runs in this repo, and the 2026-12-11 to 12-15 1080 Ti folders (IQ3_XXS, EP2 determinism, sFNX, DeepSeek, the 12-15 bench queue, 64 GB RAM), whose raw logs are here but have not been counted yet. The total is still a floor.
- **The earlier laptop programs are not in this table.** `p14-krackan/2026-10-01` through
  `2026-11-20`, `dell/kato-eval` and `longmemeval` have their own raw files but were never
  added to the count. The total is still a floor.
- **Eval cases are not counted as benchmark runs.** The LangChain suites (3 × 66 cases)
  and HumanEval (164 completions) measure capability, not serving performance — they are
  receipts for the quality claims, not part of the 215+ throughput-experiment count.
- Some campaign TSVs overlap conceptually (re-runs after code fixes are kept — e.g. the
  frank pre/post loop-rebuild files); the 2026-06-27 count of 215+ predates several of the
  archived TSVs being consolidated here, which is why the countable total (268+ TSV rows
  alone) now exceeds the public claim. The public number is a floor, not a ceiling.
- **Milestone experiments:** the "30+ milestone experiments" phrasing on the website counts
  the entries on the [localfamo.us](https://localfamo.us) interactive timeline (31 as of
  2026-06-27). Program-level verdict documents are indexed in
  [RESULTS.md](RESULTS.md) — the timeline is finer-grained than the program index.
