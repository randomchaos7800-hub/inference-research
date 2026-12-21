# Official Strata 0.2.36 NemoChonk-Nano-95B-A7B on 2x GTX 1080 Ti (2026-12-20)

Same box as the [0.2.35 receipt](../strata-0235-nemochonk-20261219/README.md) and the [12-17 hand port](../mistral5-nano-strata-20261217/README.md): `cha0tikbench`, 2x EVGA GTX 1080 Ti 11 GB (`sm_61`, PCIe 3.0 x8/x8), i7-9700K, 62 GB RAM, open `nvidia_rs` 0.4.0 with 580.178.04 userspace (nvidia-smi inside the run), CUDA 12.9 engine build.

**Credit.** Strata is Niko's (coldniko, [Niko1221/Strata](https://github.com/Niko1221/Strata)). v0.2.36 includes five merged Pascal PRs from Adam Fugate ([@DeathscytheUltr](https://x.com/DeathscytheUltr), GitHub [@ibbobud](https://github.com/ibbobud)): [#10379](https://github.com/Niko1221/Strata/pull/10379) sm_61 linking, [#10388](https://github.com/Niko1221/Strata/pull/10388) `NCX_PP_DP4A`, [#10389](https://github.com/Niko1221/Strata/pull/10389) `NCX_GROUPED_DP4A`, [#10399](https://github.com/Niko1221/Strata/pull/10399) `NCX_BF16_F32`, [#10437](https://github.com/Niko1221/Strata/pull/10437) `--peer-pool`.

## Short answer

**0.2.36 is a large prefill win on this box, and a smaller decode win. One card now prefills Compact at 270 tok/s where 0.2.35 did 68. Passing `--peer-pool` by hand uses both cards and reaches 343 tok/s at 2,441 tokens, 277 at 16K, and 273 at 32K. Empty-context decode is 31.8 to 33.5 tok/s. Adam's Titan Xp numbers are still faster. The official two-card planner starts and stays on one card. It does not exit 6.**

| | Empty decode | Prefill ~2.4K | Prefill 16K | Prefill 32K | Decode after a long fill |
|---|--:|--:|--:|--:|--:|
| 0.2.35 Compact, default, 1 card | 15.25 | 67.84 |  | 67.97 | 20.61 at 2,441 |
| 0.2.35 Compact, `--cpu-experts 7` | 28.40 | 67.82 |  | 68.00 | 29.62 at 2,441, 28.11 at 32K |
| 0.2.35 Ultra, default / `--cpu-experts 7` | 15.20 / 26.96 | 73.37 |  | 74.02 | 29.79 at 2,441 (default) |
| **0.2.36 Compact, default (4 CPU threads), 1 card** | **31.75** | **270.32** | **205.98** | **204.12** | 32.29 at 2,441, 30.80 at 32K |
| 0.2.36 Compact, `--cpu-experts 7`, ctx 131072 | 33.50 | 274.86 | 205.68 | 204.33 | 32.45 at 2,441, 32.89 at 32K |
| 0.2.36 Compact, `--cpu-experts 7`, ctx 32768 | 33.16 | 275.09 | 205.73 | 203.81 | 31.10 at 2,441, 32.90 at 32K |
| **0.2.36 Compact, `--peer-pool` (both cards, flag the planner does not pass)** | 31.85 | **342.84** | **276.87** | **273.36** | **50.71 at 2,441, 39.78 at 32K** |
| 0.2.36 Ultra, default, 1 card | 31.15 | 232.17 | 159.39 | 158.57 | 32.67 at 2,441, 29.65 at 32K |
| 0.2.36 Ultra, `--cpu-experts 7` | 33.05 | 232.05 | 159.41 | not run | 32.58 at 2,441, 32.04 at 16K |
| 0.2.36 Ultra, `--peer-pool` | 30.33 | 276.53 | 201.00 | not run | 34.74 at 2,441, 34.21 at 16K |
| Our 12-17 hand port, 2 cards, MXFP4 GGUF | 41.50 | ~227 at 3K |  | 234.24 | 33.05 at 32K |
| Adam Fugate, 2x Titan Xp 12 GB, 128K | chat 41.4, agent 49.0 | 379 at 4K | 363 | 343 |  |

Empty decode is the median of 5 x 128 tokens. Prefill is one cold fill. Long decode is the median of 3 x 64 after the 2,441-token prefill, or the single needle generation at 16K/32K. Tok/s are the engine's generated tokens / `tg_ms` and prompt tokens / `pp_ms`.

- **Against 0.2.35.** Compact prefill at 2,441 tokens is 270 vs 67.8 (4.0x). At 32K it is 204 vs 68.0 (3.0x). Empty decode is 31.75 vs 15.25. Part of that decode gap is a default change: 0.2.36 turns CPU experts on (4 threads) because the pinned host link measures 6.0 GB/s. 0.2.35 left them off. The same `--cpu-experts 7` flag is 33.50 vs 28.40 (1.18x). Extra threads do not move prefill (270 vs 275). The prefill jump is the Pascal DP4A stack, which the engine selects by itself on sm_61: `pp_dp4a + grouped_dp4a X16 + bf16_f32`. The log says `grouped prefill experts active (DP4A X16)`.
- **Against our hand port.** Empty decode is still behind (33.5 vs 41.5). Prefill is ahead (270 on one card, 343 with the pool, vs ~227). The weights are different: official Compact/Ultra strata packs vs the hand port's AtomicChat MXFP4 GGUF.
- **Against Adam's 2x Titan Xp.** His 4K / 16K / 32K prefills are 379 / 363 / 343. Our closest run is Compact `--peer-pool`: 343 at 2,441 tokens, 277 at 16K, 273 at 32K. His chat decode is 41.4 and his agent figure is 49.0. Our empty decode is 31.8 to 33.5. After 2,441 tokens the Compact pool decodes at 50.7, and at 32K it decodes at 39.8. These are 11 GB 1080 Tis at x8/x8. They are not his 12 GB Titan Xps.
- **Two cards.** The v0.2.36 planner, given both 11 GB cards, emits a one-card plan and the warning "Multi-GPU peer mode requires both cards to hold all experts in video memory; using the lead card with RAM offload instead." That plan starts. Exit code 0. It does not exit 6. Explicit `--peer-device 1` without `--peer-pool` also stays up: the log says the experts are 30.72 GiB with room 4.95 GiB on GPU 0 and 9.87 GiB on GPU 1, then "running the experts on GPU0 alone". GPU 1 memory used is 0. `--peer-device 1 --peer-pool` does use GPU 1 (10,688 MiB). The official planner does not pass `--peer-pool`.
- **Quality.** Every 16K and 32K needle (`amber-falcon-1863`) passed. Ultra matches the 12-17 llama.cpp greedy reference on three of five prompts (Australia 21/21, time math 64/64, the 2,469-token needle 44/44) and runs 14/32 and 41/64 on the other two. Compact still diverges in the first 2 to 10 tokens. Same shape as the 0.2.35 receipt.
- **What failed, and what was skipped.** Listed below. No Xid lines, no card over 66 C, no reboot. Production Strata, `llama-qwen4.service`, `cfg-serve-qwen4.json`, and `~/nvdriver` were not modified.

## Production downtime

| Window | Take | `loaded: true` again | Down |
|---|---|---|---|
| Attempt 0. System `python3` has no `regex`, so the harness exited before any model load | 16:32:28 | 16:32:48 | 20 s |
| The measurements in this receipt | 16:35:09 | 17:12:41 | 37 min 32 s |

Both are inside the 90 minute limit. The 85 minute watchdog was armed before the take, saw `WINDOW_DONE`, and did not force a free. At 17:13:37, after this window had already returned the cards, `gpu-owner-ctl` became `agy restack3 1080 Ti regression + #631` and `llama-qwen4.service` went inactive again. That take belongs to the other session. The card-0 playtest (`qwen4-play.service`, user unit, `static`) came back when we freed the cards, then the watcher stopped it when the owner changed. `~/.local/state/qwen4-play.disabled` was absent. It was not created or removed.

## Versions and hashes

| Item | Value |
|---|---|
| Strata release | v0.2.36, commit `498e83443241ed51e7054ce5c89dcd90406aa10f` |
| Engine | `strata-nemochonk` 0.1.87, build `498e83443241+cuda12.9-x86_64`, archs `61;70;75;80;86;89;90;120a`, `min_driver` 575.51 |
| Engine tarball | `strata-nemochonk-0.1.87-linux-x86_64-cuda-cuda12.tar.gz`, sha256 `dd0ff06d1244912c2f0f7fc1a4d704a9cfe065d3cc9b1e044c79eecfefd26fec` (GitHub `SHA256SUMS.txt`, `sha256sum -c` OK) |
| Engine binary | sha256 `6936737d65b3a75542ee7b261b2aa94edb84b44fd67a2e7207512045339c63e1` (335,747,328 bytes, matches `engine-component.json`) |
| Compact pack | 38,153,666,560 bytes, `27d479070590101277acbeed0efdc0c525b0ee06bbc5b14d464e208560a60812` (same file as the 0.2.35 receipt) |
| Ultra pack | 50,699,124,736 bytes, `ee07f145f15acf958082bae3028c328d13b88d1acc2140597dc1cffc2c84eb1c` (same file as the 0.2.35 receipt) |
| Tokenizer | HF `SHA256SUMS.txt`, 8/8 OK |
| Driver | nvidia-smi inside each run: `580.178.04`. Module `nvidia_rs` version `0.4.0` (read from `/sys/module/nvidia_rs/version` after the window) |
| Install path | `~/engines/strata-0236/` and `~/models/nemochonk-strata-0236/` on the bench. Production `~/engines/strata` was not touched |

DMTP5 (`af6e0322…`) and the Vision pack were not downloaded. The source tarball download failed because GitHub's archive response has no Content-Length. The planner and tokenizer code are a sparse clone of tag v0.2.36 at `498e834`.

## What the runs actually were

Method matches the 0.2.35 receipt: official `strata-nemochonk --serve` over the stdin/stdout `GEN` protocol, launched with `rmapi_namespace_launcher.py`, one discarded 32-token warmup, then 5 x 128 empty, a 2,441-token cold prefill (Nauta text + BOS) plus 3 x 64, five greedy prompts, and needle fills. New in this run: a 16K needle (15,872 prompt tokens) as well as 32K (32,256). The harness Python is `~/engines/strata-venv/bin/python`, the same interpreter the 0.2.35 receipt used.

The v0.2.36 planner, after `bench-gpu take` freed RAM (61.43 GiB available of 62.63), emits `--ctx 131072` and `--ram-gib 30.48` (Compact) or `42.17` (Ultra). Tier is hybrid, KV is elastic bf16, so a 32,768 context and a 131,072 context reserve a similar initial KV. The ctx 32768 Compact row matches the 128K row, which is the check against the old fixed `--ctx 32768` receipt.

Default CPU experts are on. Every one-card log says `host link 6.0 GB/s (pinned H2D): CPU experts on` and `CPU experts: 4 threads` unless `--cpu-experts 7` was passed. Speculative decode stays off under 40% of experts in VRAM. It turned on only for Compact `--peer-pool` (46%). `pred_drafted` and `pred_accepted` were 0 on every recorded sample, and the INFO line says `mtp=0`. No drafter file was loaded. The Compact pool's 50.7 tok/s decode is fewer expert lookups (about 18k vs 33k on the 64-token continuation), which is the second card holding a static shard.

| Config | GPU 1 | VRAM used at end | Max temp | Peak power |
|---|---|---|--:|--:|
| Compact, one card | idle | GPU0 11,052 / 11,264 MiB, GPU1 0 | 66 C | 344 W / 24 W |
| Compact `--peer-pool` | 3,947 experts, 9.87 GiB, plus a 5.05 GiB hot pool on GPU 0, 20.85 GiB pinned RAM | 11,050 and 10,690 MiB | 66 C | 332 W / 259 W |
| Ultra, one card | idle | GPU0 11,052 MiB, GPU1 0 | 64 C | 327 W / 24 W |
| Ultra `--peer-pool` | 3,171 experts, 9.87 GiB, plus a 5.05 GiB hot pool on GPU 0, 32.34 GiB pinned RAM | 10,940 and 10,690 MiB | 66 C | 341 W / 218 W |

`runs/xid-before.txt` and `runs/xid-after.txt` are empty. No `Xid` or `NVRM:` lines. No config was paused for temperature. The watchdog's stop line is 85 C.

## Failures and gaps

1. **Attempt 0 (16:32:28 to 16:32:48).** The runner called system `python3`. Strata's tokenizer imports `regex`, which that interpreter does not have. The script walked every config in about a second, wrote no JSON, and freed the cards. Production was back in 20 seconds. The real window uses `~/engines/strata-venv/bin/python` and refuses the take if the tokenizer import fails.
2. **Source tarball.** The downloader requires Content-Length. GitHub's codeload archive is chunked, so that fetch failed. Packs and the engine tarball completed and were hashed. Source is the sparse git checkout.
3. **DMTP5 not rerun.** On 0.2.35 the drafter was slower (−10% Compact, −14% Ultra) and the planner leaves drafting off under 12 GiB. It was not re-downloaded.
4. **No 32K fill for Ultra `--cpu-experts 7` or Ultra `--peer-pool`.** The runner skipped those two stages. The window ended with about 35 minutes of the 72 minute budget left, so this is a hole in the script, not a timeout. Ultra default does have the 32K fill (158.57 tok/s prefill, 29.65 decode, needle passed). Compact `--peer-pool` has it too (273.36 / 39.78, needle passed).
5. **Ultra default 16K decode was 18.2 tok/s on a 50-token generation.** The same length with `--cpu-experts 7` was 32.0, and the 32K generation (108 tokens) was 29.6. The 18.2 figure is one short sample.
6. **Planner two-card path.** It starts, and it does not place experts on the second card. The hybrid that uses both cards is `--peer-pool`, which the app does not pass.
7. **Signatures.** `.sig` files were not checked. Hashes were.

Per-run JSON, engine logs, and key lines are in [runs/](runs/). The harness is in [harness/](harness/).
