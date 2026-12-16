# GSQ-RCO IQ3_XXS on 2x GTX 1080 Ti: report (2026-12-11)
Saved by home 1 from the coordinator's final reply, because its Write call was refused. Raw data: speed-table.txt, lmx-runs/, long/, logs/, patches/.

## Verdict
**Don't replace production UD-IQ4_NL.** IQ3_XXS has 2.7-3.5x the KLD of UD-IQ4_NL. On production's 1-card Strata setup it gives only +14% / +3% decode, and about 15% slower prefill. The win is Chinook on 2 cards (127.4 / 113.7 vs 54.7 / 44.4), and only if a 2-card lane is wanted and the quality loss is acceptable. A real-task A/B would settle that.

## Support (sm_61), after our code
| Engine | Status |
|---|---|
| llama.cpp a105b19 | native |
| Strata | was refused at load (IQ2_XXS/XS/S down); now native. Branch `iq3xxs-native` c473bd861 (one line in `STRATA_D_FMTS`); dequant bit-exact vs ggml |
| Chinook v0.9.4 | converted 10 down layers to Q8_0; now native for 4 down formats (IQ1_M gate/up is still converted). Branch `iq3xxs-native`, about +1.7k lines (abf40b6, 15cb67b, 900bee8, 66a4c31, d24020d, 4e0c9f8); parity bit-exact dequant, down-kernel error ≤2.7e-7 |

Nothing is pushed. Patches are in patches/.

## Speed (LMX prompts, dry-run, 32K; decode tok/s, reasoning / code)
| Engine | Model | Cards | MTP | Decode | Notes |
|---|---|---|---|---|---|
| Chinook | UD-IQ4_NL | 2 | on | 54.7 / 44.4 | spills |
| Chinook | IQ3_XXS | 2 | on | 127.4 / 113.7 | 7.8 GiB/card, resident |
| Chinook | IQ3_XXS | 2 | off | 95.5 / 95.6 | |
| Chinook | IQ3_XXS | 1 | on | 57.5 / 52.9 | spills |
| llama.cpp | UD-IQ4_NL | 2 | off | 56.6 / 55.6 | |
| llama.cpp | IQ3_XXS | 2 | off | 54.5 / 53.3 | |
| llama.cpp | IQ3_XXS | 2 | on | 88.0 / 66.9 | |
| Strata | UD-IQ4_NL | 2 | on | 92.1 / 82.0 | |
| Strata | IQ3_XXS | 2 | on | 97.9 / 79.8 | resident |
| Strata | UD-IQ4_NL | 1 (prod) | on | 78.4 / 72.1 | 84% cache hit |
| Strata | IQ3_XXS | 1 | on | 89.1 / 74.3 | 94% cache hit |

Prefill at 4.4K is slower on IQ3_XXS: Strata 680 vs 890; llama.cpp 1300 vs 1470.

## Quality (vs Q8_0 reference, 64x512)
| Model | Wiki PPL | Wiki KLD | Code KLD | Code same-top-p |
|---|---|---|---|---|
| UD-IQ4_NL | 7.177 | 0.0573 | 0.0442 | 95.8% |
| IQ3_S | 7.272 | 0.1240 | 0.1256 | 93.3% |
| IQ3_XXS | 7.311 | 0.1568 | 0.1569 | 92.5% |

The model card's "100.2%" is end-task accuracy, not distribution fidelity; we didn't run those benchmarks.

## Incident
Card 0 degraded after about 14:36: two-card launches failed "busy", with notes 53430001 dead0002/dead0004. Home 1 rebooted the bench at 15:35. Afterwards the two-card CUDA check and the cross-card transfer are OK, and production is back.

## Open
- Decide on a 2-card Chinook lane plus a real-task A/B.
- Upstream the branches?
- Lost rows: Chinook IQ3_S, Strata IQ3_XXS no-MTP.
- 101 GB of reference data on the bench (Q8_0 60 GB plus the BF16 n-gram table 41 GB), deletable when done.
