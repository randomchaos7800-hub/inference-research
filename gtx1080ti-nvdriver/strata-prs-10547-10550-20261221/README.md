# Strata PRs 10547, 10548, 10550 on 2x GTX 1080 Ti (2026-12-21)

Same box and same method as the [0.2.36 receipt](../strata-0236-nemochonk-20261220/README.md): `cha0tikbench`, 2x EVGA GTX 1080 Ti 11 GB (`sm_61`, PCIe 3.0 x8/x8), i7-9700K, 62 GB RAM, open `nvidia_rs` 0.4.0, nvidia-smi driver `580.178.04` inside each run. Same Compact and Ultra packs, same prompts (empty decode, cold prefill at 2,441 / 15,872 / 32,256 tokens), same `--ram-gib` the planner emitted after the take (Compact 30.48, Ultra 42.17).

**Credit.** Strata is Niko's (coldniko, [Niko1221/Strata](https://github.com/Niko1221/Strata)). The three open PRs are Adam Fugate's ([@DeathscytheUltr](https://x.com/DeathscytheUltr), GitHub [@ibbobud](https://github.com/ibbobud)): [#10547](https://github.com/Niko1221/Strata/pull/10547) cuBLAS WY GDP prefill and X8 trunk DP4A on Pascal, [#10548](https://github.com/Niko1221/Strata/pull/10548) opt-in layer-major prefill super-batching with `--peer-pool` (`NCX_PEER_PP=1`), [#10550](https://github.com/Niko1221/Strata/pull/10550) `trunk_dp` and `expert_i8=2` by default on `sm_61`.

## Short answer

**On this box the prefill gain is #10547 alone, and the decode gain is #10550. #10548 is slower here. Stacking all three keeps the decode gain and gives back most of the long-prefill gain.**

Adam measured the stack on dual TITAN Xp 12 GB with `--peer-device 1 --peer-pool --peer-staged`, and reported a prefill increase between 14% and 24%. These cards are 11 GB at PCIe 3.0 x8/x8. The runs below use the same `--peer-pool` flags as the 0.2.36 receipt, without `--peer-staged`.

Compact, `--peer-pool`, tok/s. Empty decode is the median of 5 x 128. Prefill is one cold fill. Decode at 2,441 is the median of 3 x 64 after that fill.

| | Empty decode | Prefill 2,441 | Prefill 16K | Prefill 32K | Decode at 2,441 |
|---|--:|--:|--:|--:|--:|
| 0.2.36 official binary | 31.85 | 342.84 | 276.87 | 273.36 | 50.71 |
| Same build, PR defaults off (control) | 31.79 | 339.68 | 272.36 | 271.79 | 50.36 |
| **#10547 alone** | 31.36 | **386.39** | **301.11** | **301.32** | 50.15 |
| #10548 alone (`NCX_PEER_PP=1`) | 31.07 | 326.59 | 254.28 | 252.21 | 47.03 |
| **#10550 alone** | **39.97** | 337.33 | 271.48 | 271.56 | **66.90** |
| All three | 39.91 | 373.77 | 280.09 | 277.78 | 62.83 |

Against the official 0.2.36 binary, #10547 alone is +12.7% / +8.8% / +10.2% prefill at 2,441 / 16K / 32K, and empty decode stays flat (31.36 vs 31.85). #10550 alone is +25.5% empty decode (39.97 vs 31.85) and +31.9% decode after the 2,441 fill (66.90 vs 50.71), with prefill flat. #10548 alone is −3.9% / −6.6% / −7.2% prefill versus the same-build control. All three together are +9.0% / +1.2% / +1.6% prefill and +25.3% empty decode versus the official binary.

The same-build control (env flags the PRs document for restoring the 0.2.36 defaults) sits within 2% of the official binary on every peer-pool cell. The largest gap is the 16K prefill, 272.36 versus 276.87. The deltas above are the PR code, measured on one `sm_61` binary.

One card, Compact, PR defaults (#10547 and #10550; #10548 does not apply without a peer). Official 0.2.36 in parentheses.

| | Empty decode | Prefill 2,441 | 16K | 32K | Decode at 2,441 |
|---|--:|--:|--:|--:|--:|
| Default, 4 CPU threads | 39.87 (31.75) | 299.57 (270.32) | 220.95 (205.98) | 219.87 (204.12) | 50.22 (32.29) |
| `--cpu-experts 7` | 46.07 (33.50) | 303.55 (274.86) | 220.95 (205.68) | 220.98 (204.33) | 49.02 (32.45) |

Ultra, all three on Compact's peer path and the one-card defaults. Official 0.2.36 in parentheses. The 0.2.36 receipt has no Ultra peer 32K number.

| | Empty decode | Prefill 2,441 | 16K | 32K |
|---|--:|--:|--:|--:|
| Ultra `--peer-pool` + `NCX_PEER_PP=1` | 35.57 (30.33) | 292.67 (276.53) | 202.73 (201.00) | 204.20 |
| Ultra default, 1 card | 37.12 (31.15) | 253.15 (232.17) | 166.72 (159.39) | 168.71 (158.57) |
| Ultra `--cpu-experts 7`, 1 card | 41.85 (33.05) | 253.30 (232.05) | 167.00 (159.41) | not run |

Every 16K and 32K needle (`amber-falcon-1863`) passed. `pred_drafted` and `pred_accepted` were 0 on every recorded sample. Max temperature 68 C. No Xid lines. No card was paused.

## What each PR changes, and whether they stack

All three are open against `69332f62e` (main, the v0.2.36.1 base, one small pp-pool hotfix past the v0.2.36 tag `498e834`). They touch `engine/src/nemochonk/ncx/` only. Cherry-pick onto that base applied cleanly, in the order #10547, #10548, #10550. One `ncx` binary contains all three. Each-alone rows turn the other PRs off with the env overrides the PR text names (`NCX_GDP_FAST`, `NCX_PP_X16`, `NCX_TRUNK_DP`, `NCX_EXP_I8`, `NCX_PEER_PP`).

- **#10547** turns Pascal's default GDP prefill back to cuBLAS FP32 WY (`NCX_GDP_FAST` default off below `sm 70`) and sets trunk DP4A to one plane (`pp_x16 = 0`). This is the prefill result. On Compact `--peer-pool` it is the fastest prefill in the window: 386 / 301 / 301. Decode does not move.
- **#10550** turns on hardware DP4A single-token trunk GEMV and 16-bit-activation DP4A decode experts for `sm >= 61`. This is the decode result. Empty decode goes to 40.0 and the 2,441-token continuation goes to 66.9. Prefill stays on the control line. With `--cpu-experts 7` on one card, empty decode is 46.07, up from 33.50 on the official binary.
- **#10548** is opt-in. With `NCX_PEER_PP=1` the log does fire `[pp-pool] prefill chunk 1024 (super 15872, S=16, ...)`. On this direct `--peer-pool` link the 16K fill still uploaded 184 GiB of expert slabs (87,643 copies) and the 32K fill uploaded 368 GiB. Adam's TITAN Xp note for the same patch, with `--peer-staged`, was 15.47 GiB uploaded once at 16K and 31.14 GiB at 32K. Here the extra path is slower than leaving it off. His PR text says direct P2P was not measured on his host.

#10547 and #10550 stack: the one-card rows carry both the prefill bump and the decode bump. Adding #10548 on top of them cuts the peer-pool prefill from 386 / 301 / 301 back to 374 / 280 / 278.

## What the runs actually were

The harness is the 0.2.36 harness with two additions: `NCX_*` values are passed through `sudo env` into the namespace launcher (that launcher inherits the environment and execs the binary), and a per-call timer kills the engine if a generation emits nothing for 420 seconds. Prompts, tokenizer, corpus, and pack paths are the ones from the 0.2.36 receipt. Stages were empty decode, the 2,441-token cold fill, and the 16K and 32K needles. The llama.cpp greedy parity prompts were not repeated.

Build, with production still serving: CUDA 12.9.86 nvcc, host `g++-14.4.0` (the box's default g++ is 16, which CUDA 12.9 refuses), `-DCMAKE_CUDA_ARCHITECTURES=61`, target `ncx`. The binary is installed as `strata-nemochonk` under `~/engines/strata-prs-10547-10550/engine/` and linked against that CUDA's `libcudart`, `libcublas`, and `libcublasLt`. Production `~/engines/strata`, `llama-qwen4.service`, and `~/nvdriver` were not modified.

The official planner, given both 11 GB cards, still emits a one-card plan and the same warning as the 0.2.36 receipt. Explicit `--peer-device 1 --peer-pool` uses GPU 1 (10,688 MiB after load, 10,690 MiB at the end). GPU 1 stays at 0 MiB on the one-card rows.

## Production downtime

| Window | Take | `loaded: true` again | Down |
|---|---|---|---|
| This measurement | 2026-12-21 00:05:41 | 00:52:31 | 46 min 50 s |

Both clocks are the bench local time (`-08:00`). The 75 minute watchdog was armed at 00:05:40, saw `WINDOW_DONE`, and did not force a free. Health at 00:52:31 was `{"loaded": true, "service": "strata", "model": "qwen4-35b-a3b"}`. The owner returned to `serving qwen4 on strata`. `~/.local/state/qwen4-play.disabled` was absent before the take and absent after. It was not created or removed.

## Versions and hashes

| Item | Value |
|---|---|
| PR base | `69332f62ec804194c8c32070e49c8bf4610a96a8` (main at fetch time; v0.2.36.1, engine 0.1.88). One ncx commit past the v0.2.36 tag: `04fead52f` pp-pool staging readahead |
| Combined tree | `f7339212aa58c371e4c3664378c5eb0380ea69da` |
| #10547 head | `4254661290d7592e45ec036eafae2113ee02a0ff` |
| #10548 head | `72cbc887c44eeb9cffb3f20678b1870ad6328e7a` |
| #10550 head | `494c736fc4858af0ac95b903a6d0a989f843a510` |
| Built binary | `~/engines/strata-prs-10547-10550/engine/strata-nemochonk`, 41 MB, sha256 `54b236bce51df57d79a3573d27f9ff9e6fd40f0cf80ac98f32c182bbe8baf135` |
| Build | Release, `sm_61` only, CUDA 12.9.86, g++ 14.4.0 |
| Packs | Same files as the 0.2.36 receipt (`NemoChonk-Nano-95B-A7B-Compact.strata` 38,153,666,560 bytes, Ultra 50,699,124,736 bytes). Not rehashed this run |
| Driver | nvidia-smi inside each run: `580.178.04` |
| Official baseline binary | v0.2.36, `498e83443241ed51e7054ce5c89dcd90406aa10f`, engine 0.1.87, from the 0.2.36 receipt |

## Failures and gaps

1. **#10548 on this link.** The super-batch runs, and prefill is slower than the control. Adam's gain was measured with `--peer-staged`. This window did not pass `--peer-staged`, because the 0.2.36 receipt did not either. Direct `--peer-pool` is the comparison he had not published for an x8/x8 pair.
2. **No separate binaries per PR.** Each-alone rows are env overrides on the combined binary. The control row is the check: with those overrides set back to the 0.2.36 defaults, Compact `--peer-pool` matches the official binary within 2%.
3. **Ultra `--cpu-experts 7` has no 32K fill.** The 16K needle passed (167.00 tok/s prefill, 37.25 decode). The 0.2.36 receipt also skipped that 32K cell.
4. **No llama.cpp greedy parity this window.** The 16K and 32K needles all passed. The five short prompts from the 0.2.36 receipt were not rerun.
5. **Pack hashes.** The files were not hashed again. Sizes and paths match the 0.2.36 receipt.
6. **Nothing else failed.** No config timed out, no engine exit before READY, no Xid, no thermal stop, no reboot. `runs/xid-before.txt` and `runs/xid-after.txt` are empty.

Per-run JSON, engine logs, and key lines are in [runs/](runs/). The harness is in [harness/](harness/).
