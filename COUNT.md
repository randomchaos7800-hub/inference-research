# How "215+ benchmark runs" is counted

The public claim is **215+ raw benchmark runs as of 2026-06-27** — a floor, frozen at the
date it was first published. The current countable total from the table below is
**901 runs (as of 2026-12-06)**: 491 from the tower era (counted 2026-07-09, after the
April–May campaign archive was consolidated onto this branch) plus 410 from the two programs
added in December 2026. Here is what the count includes and how to audit it from this repo alone:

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
| **December 2026 subtotal** | | **410** |

Notes on honest counting:

- **Runs that produced no number are not counted.** The 1080 Ti program has 6 `llama bench`
  invocations that hung and 29 server launches that failed to load; they are in the same
  TSVs, marked, and excluded from the totals above. Driver-timing logs
  (`gtx1080ti-nvdriver/ctx-create/`, 84 runs) and the cuDNN and airflow tests are not
  inference benchmark runs and are not counted either.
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
