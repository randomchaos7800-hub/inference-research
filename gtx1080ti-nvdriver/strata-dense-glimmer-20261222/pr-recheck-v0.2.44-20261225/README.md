# Recheck of Strata PRs #11000 and #11018 on v0.2.44

2026-12-25, one GTX 1080 Ti (sm_61), i7-9700K, CUDA 12.9, `nvidia_rs`. Main is `464a7bde8` (v0.2.44). #11000 is `6b07f081d`, #11018 is `a6dd2c517`, both merged with that main.

| run on card 0 | result |
| --- | --- |
| `glimmer_unit_tests`, main | **fails**, exit 1 after 9 passes, at the Q4_K T=32 label check |
| `glimmer_unit_tests`, #11018, default | exit 0, 17 pass, 6 skip |
| `glimmer_unit_tests`, #11018, `GLIMMER_SM61_DP4A=0` | exit 0, 17 pass, 6 skip |
| CUDA 12 package, main's arch list, one token | **fails**, exit 1, `glimmer_gemv_q8_1` |
| CUDA 12 package, #11000's arch list, one token | exit 0 |
| same package, 172-token prompt, 256 tokens, ctx 32768, greedy | 12.55 tok/s decode, one run |

Both packages were built from the #11000 tree; only the arch list differs. All 30 sm_70 to sm_90 cubins are byte-identical, and the new list adds five sm_61 ones (`build/cubins-*.txt`). Peak 72 C.

`checks/` has Strata's own `tools/check`: the full Linux set on #11000 and on clean main, and `cmake-cpu,docs` on #11018. There are failures, and they are the same tests on both sides.

`py-serve` was split in three. The second part hung on both sides in `test_vision_workdir.py`, a known test deadlock (Strata PR #11035). I stopped it after 55 minutes (`*-serve2-hung.log`), reran the other 95 files with plain pytest (846 passed, 0 failed on both, `*-serve2.log`), and ran the deadlocked file alone with a 60 s limit (`*-workdir.log`).

`gpu/` has commands and raw output, `build/` has the build logs and `gpu-1225.sh`, the script that ran it. GPU serial identifiers were removed from `gpu/env.txt`; nothing else was edited.
