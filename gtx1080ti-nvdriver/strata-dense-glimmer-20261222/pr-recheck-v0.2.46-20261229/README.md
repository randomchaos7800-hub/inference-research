# Our two Strata PRs on main after v0.2.46 (2026-12-29)
Both still needed, both work on a GTX 1080 Ti. Merged with main `60ae5d102`.

| GTX 1080 Ti, same session | Plain main | With our PR |
|---|---|---|
| Glimmer unit tests ([#11018](https://github.com/Niko1221/Strata/pull/11018), `cec8c2b7a`) | stops after 10 passes at line 2236 | all 24 selected tests pass (18 pass, 7 skip lines) |
| CUDA 12 package, one token ([#11000](https://github.com/Niko1221/Strata/pull/11000), `4358a1b07`) | fails: no Pascal code in it | works |
| CUDA 12 package, 256 tokens | not run | 12.7 tok/s, one run |

- The new package adds five Pascal (sm_61) code objects. The other 30 are byte for byte the same as in a build without Pascal. It grows from 324.6 to 354.2 MB.
- "Plain main" for the package is the old card list built from the same tree.
- `tools/check` steps docs, snapshot and cmake-cpu give the same result with #11000 and on plain main: two docs failures, two AMD test failures, and a snapshot step that hit its 15-minute limit on both.
- The 256-token reply is readable English (`gpu-1355/pkg-new-256.txt`). That is a look at one answer, not a quality test.
- **What went wrong:** the builds ran the bench out of memory and the system stopped the 95B we serve on the same machine. Our 5 GB build limit was never enforced. The GPU tests ran after that, with the 95B unloaded.
- Not run: Windows build, any other card, the rest of `tools/check`.

Card: PCIe slot 41:00.0, driver nvdriver v3.6.8 with NVIDIA's 580.178.04 userspace, CUDA 12.9, kernel 7.3.6. Highest temperature 59 C. Model: Muse Glimmer 1.5 30B GSQ-RCO-IQ2_XS, checksum in the [main receipt](../README.md).
Files: `gpu-1355/` runs, `r/` build logs, `cubins/` checksums, `*.diff` the two PRs against main.
