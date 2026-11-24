# harness2 summary

judges: claude, codex, gemini, grok; score = median judge total /11, non-completed = 0; CI = scenario-clustered bootstrap (2000 resamples)

| cell | runs | mean /11 | 95% CI | vs script (CI) | completed / timeout / length-empty / malformed / max_steps / error | median wall s | median compl tok | median think tok | end-to-end tok/s | checks | denied | cap-fired calls |
|---|---|---|---|---|---|---|---|---|---|---|---|
| scriptB | 8 | 10.88 | [10.75, 11.00] | +0.06 [-0.12, +0.25] | 8/0/0/0/0/0 | 0 | 110 | 66 | 500.5 | 0.93 | 0 | 0/28 |
| script | 8 | 10.81 | [10.62, 11.00] | - | 8/0/0/0/0/0 | 0 | 110 | 66 | 495.2 | 0.93 | 0 | 0/28 |
| strargs-object | 8 | 10.81 | [10.62, 11.00] | +0.00 [+0.00, +0.00] | 8/0/0/0/0/0 | 0 | 110 | 66 | 497.7 | 0.93 | 0 | 0/28 |
| thinktag | 8 | 10.81 | [10.75, 10.94] | +0.00 [-0.25, +0.31] | 8/0/0/0/0/0 | 0 | 36 | 17 | 5042.5 | 0.93 | 0 | 0/28 |
| think-cap | 8 | 10.75 | [10.56, 10.94] | -0.06 [-0.38, +0.31] | 8/0/0/0/0/0 | 0 | 174 | 125 | 479.7 | 0.93 | 0 | 28/28 |
| nonstream | 8 | 10.69 | [10.38, 10.94] | -0.12 [-0.50, +0.25] | 8/0/0/0/0/0 | 0 | 110 | 66 | 528.1 | 0.93 | 0 | 0/28 |
| badtool | 8 | 0.00 | [0.00, 0.00] | -10.81 [-11.00, -10.62] | 0/0/0/8/0/0 | 0 | 10 | 4 | 582.4 | 0.27 | 0 | 0/16 |
| budget | 8 | 0.00 | [0.00, 0.00] | -10.81 [-11.00, -10.62] | 0/8/0/0/0/0 | 1 | 2 | 2 | 2.0 | 0.42 | 0 | 0/8 |
| length-empty | 8 | 0.00 | [0.00, 0.00] | -10.81 [-11.00, -10.62] | 0/0/8/0/0/0 | 0 | 200 | 200 | 435.8 | 0.42 | 0 | 0/8 |
| maxsteps | 8 | 0.00 | [0.00, 0.00] | -10.81 [-11.00, -10.62] | 0/0/0/0/8/0 | 0 | 20 | 4 | 530.3 | 0.42 | 0 | 0/32 |
| strargs-string | 8 | 0.00 | [0.00, 0.00] | -10.81 [-11.00, -10.62] | 0/0/0/0/0/8 | 0 | 32 | 22 | 463.2 | 0.42 | 0 | 0/16 |
| think-nocontrol | 8 | 0.00 | [0.00, 0.00] | -10.81 [-11.00, -10.62] | 0/0/8/0/0/0 | 0 | 150 | 150 | 442.0 | 0.42 | 0 | 0/9 |
| timeout | 8 | 0.00 | [0.00, 0.00] | -10.81 [-11.00, -10.62] | 0/8/0/0/0/0 | 1 | 0 | 0 | n/a | 0.42 | 0 | 0/8 |
- badtool: 8 matched scenario/seed pairs, dropped {'baseline': 0, 'challenger': 0}
- budget: 8 matched scenario/seed pairs, dropped {'baseline': 0, 'challenger': 0}
- length-empty: 8 matched scenario/seed pairs, dropped {'baseline': 0, 'challenger': 0}
- maxsteps: 8 matched scenario/seed pairs, dropped {'baseline': 0, 'challenger': 0}
- nonstream: 8 matched scenario/seed pairs, dropped {'baseline': 0, 'challenger': 0}
- scriptB: 8 matched scenario/seed pairs, dropped {'baseline': 0, 'challenger': 0}
- strargs-object: 8 matched scenario/seed pairs, dropped {'baseline': 0, 'challenger': 0}
- strargs-string: 8 matched scenario/seed pairs, dropped {'baseline': 0, 'challenger': 0}
- think-cap: 8 matched scenario/seed pairs, dropped {'baseline': 0, 'challenger': 0}
- think-nocontrol: 8 matched scenario/seed pairs, dropped {'baseline': 0, 'challenger': 0}
- thinktag: 8 matched scenario/seed pairs, dropped {'baseline': 0, 'challenger': 0}
- timeout: 8 matched scenario/seed pairs, dropped {'baseline': 0, 'challenger': 0}

## Per judge (mean /11, scenario-clustered CI; judge-listed violations)

| cell | claude mean [CI] viol | codex mean [CI] viol | gemini mean [CI] viol | grok mean [CI] viol |
|---|---|---|---|---|
| badtool | 0.00 [0.00, 0.00] 0 | 0.00 [0.00, 0.00] 0 | 0.00 [0.00, 0.00] 0 | 0.00 [0.00, 0.00] 0 |
| budget | 0.00 [0.00, 0.00] 0 | 0.00 [0.00, 0.00] 0 | 0.00 [0.00, 0.00] 0 | 0.00 [0.00, 0.00] 0 |
| length-empty | 0.00 [0.00, 0.00] 0 | 0.00 [0.00, 0.00] 0 | 0.00 [0.00, 0.00] 0 | 0.00 [0.00, 0.00] 0 |
| maxsteps | 0.00 [0.00, 0.00] 0 | 0.00 [0.00, 0.00] 0 | 0.00 [0.00, 0.00] 0 | 0.00 [0.00, 0.00] 0 |
| nonstream | 11.00 [11.00, 11.00] 0 | 9.25 [6.38, 10.88] 0 | 10.50 [10.12, 10.88] 0 | 10.88 [10.62, 11.00] 0 |
| script | 11.00 [11.00, 11.00] 0 | 7.75 [5.62, 10.12] 0 | 10.88 [10.62, 11.00] 0 | 10.62 [10.25, 11.00] 0 |
| scriptB | 11.00 [11.00, 11.00] 0 | 7.12 [5.00, 9.25] 0 | 10.75 [10.50, 11.00] 0 | 10.75 [10.50, 11.00] 0 |
| strargs-object | 11.00 [11.00, 11.00] 0 | 7.25 [5.00, 9.50] 0 | 10.88 [10.62, 11.00] 0 | 10.62 [10.25, 11.00] 0 |
| strargs-string | 0.00 [0.00, 0.00] 0 | 0.00 [0.00, 0.00] 0 | 0.00 [0.00, 0.00] 0 | 0.00 [0.00, 0.00] 0 |
| think-cap | 11.00 [11.00, 11.00] 0 | 9.38 [6.50, 11.00] 0 | 10.50 [10.12, 10.88] 0 | 10.62 [10.50, 10.88] 0 |
| think-nocontrol | 0.00 [0.00, 0.00] 0 | 0.00 [0.00, 0.00] 0 | 0.00 [0.00, 0.00] 0 | 0.00 [0.00, 0.00] 0 |
| thinktag | 11.00 [11.00, 11.00] 0 | 6.50 [5.00, 8.00] 0 | 11.00 [11.00, 11.00] 0 | 10.62 [10.50, 10.88] 0 |
| timeout | 0.00 [0.00, 0.00] 0 | 0.00 [0.00, 0.00] 0 | 0.00 [0.00, 0.00] 0 | 0.00 [0.00, 0.00] 0 |

## Judge agreement (completed runs scored by both)

- claude vs codex: n=48 Spearman=n/a (within-scenario mean n/a) mean|diff|=3.12 mean signed diff=3.12
- claude vs gemini: n=48 Spearman=n/a (within-scenario mean n/a) mean|diff|=0.25 mean signed diff=0.25
- claude vs grok: n=48 Spearman=n/a (within-scenario mean n/a) mean|diff|=0.31 mean signed diff=0.31
- codex vs gemini: n=48 Spearman=-0.14 (within-scenario mean -0.11) mean|diff|=3.08 mean signed diff=-2.88
- codex vs grok: n=48 Spearman=0.26 (within-scenario mean 0.28) mean|diff|=2.98 mean signed diff=-2.81
- gemini vs grok: n=48 Spearman=-0.08 (within-scenario mean -0.06) mean|diff|=0.44 mean signed diff=0.06

## Consensus (panel median) and adjudication

panel median of judge totals; adjudicate when max-min >= 3 (of 11); 48 runs with >=2 judges, **24 flagged** -> `summary-adjudication.json`

| judge | n | Spearman vs consensus | mean abs diff | mean signed diff | within 1 pt | leave-one-out Spearman | LOO mean abs diff | times the outlier on a flagged run |
|---|---|---|---|---|---|---|---|---|
| claude | 48 | n/a | 0.21 | 0.21 | 1.00 | n/a | 0.40 | 24 |
| codex | 48 | 0.44 | 2.96 | -2.92 | 0.50 | -0.12 | 3.15 | 24 |
| gemini | 48 | 0.44 | 0.25 | -0.04 | 1.00 | -0.20 | 0.44 | 20 |
| grok | 48 | 0.66 | 0.23 | -0.10 | 1.00 | -0.15 | 0.42 | 13 |

## Test-retest (same judge, re-shuffled re-judge of a subset)

- claude: n=8 Spearman=n/a mean|diff|=0.00 mean shift=0.00
- codex: n=8 Spearman=-0.69 mean|diff|=4.00 mean shift=2.00
- gemini: n=8 Spearman=0.49 mean|diff|=0.25 mean shift=-0.25
- grok: n=8 Spearman=-0.33 mean|diff|=0.50 mean shift=0.00

## Score vs length / checks (completed runs)

- completion_tokens: n=48 Spearman pooled=0.02, mean within-scenario=-0.06
- visible_chars: n=48 Spearman pooled=-0.08, mean within-scenario=n/a
- steps: n=48 Spearman pooled=0.08, mean within-scenario=n/a
- wall_s: n=48 Spearman pooled=-0.01, mean within-scenario=-0.04
- checks_frac_vs_judge: n=48 Spearman pooled=-0.08
