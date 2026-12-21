# Strata EP2 draft PR #9420, rebase bench, 2026-12-21

Bench of the rebased `ep2-draft` tree on the 2x GTX 1080 Ti box. Raw results are the `result-*.json` files. Engine startup lines are in `engine-*.log`.

## Tree

- Upstream main at the rebase: `69332f62ec804194c8c32070e49c8bf4610a96a8`
- Branch tip that was built: `2f3580233d9642239c7c1186d6334caab054727b` (`[Engine] EP2: gather every MTP logit row before sampling`)
- Determinism fix on this branch: `9e7e59e0c014a42b05f176ae1c1191a0165fce10` (replay of `89572334e`)
- Previous PR head, kept as `ep2-draft-backup-20261221`: `3772b45b2ca6482e4068cac15a9197366df915fc`

## Box and build

2x GTX 1080 Ti 11 GB (engine log: 11168 MiB each), PCIe 3.0 x8/x8, i7-9700K, 62 GB DDR4, nvidia_rs (nvdriver) + 580.178.04, CUDA 12.9. sm_61, q4_lite, `STRATA_NATIVE_EXPERTS=ON`, `STRATA_EXPERIMENTAL_SM60=ON`, host compiler g++-14. Model UD-IQ4_NL, pack and args from `engines/strata-2card/ep2/mtp14/cfg/EP2_b3.json` (copies in `cfg-*.json`): `--spec 2`, `--mtp`, int8 KV, 32K context, `--batch 1`, `STRATA_EP2=1`.

- Before binary: `/home/dino/engines/strata-2card/build-ep2/strata`, mtime 2026-12-15 09:38, sha256 `bce71e96c691c42946fd5998fffbb780c02e103139bd0ba897d6b67cf6c8226a`. Pre-rebase PR-head binary. It was not rebuilt for this run.
- After binary: `/home/dino/engines/strata-ep2-update-20261221/build-q4lite/strata`, mtime 2026-12-21 06:28, sha256 `083f9e5cc681685c2b5dadd89e37cf0aefddb1b3b4c1253a9358cee374f0f5ea`. This rebase plus the logit gather.

Both arms came up `transport=P2P` with the output head split (`124160+124160` rows). No Xid in dmesg. Hottest temperature in these runs was 69 C.

## Sampled output, temperature 1.0, `--mtp`

One request each, after a short warmup. Prompt: "In plain English, explain how a bicycle gear works. Three short paragraphs." `temperature=1.0`, `top_p=0.95`, `top_k=20`, `presence_penalty=1.5`, `repetition_penalty=1.0`, `penalty_last_n=128`, `seed=1`, thinking off, `max_tokens=128`.

| Arm | startup | predicted_n | predicted_per_second | temps C | text |
|---|---:|---:|---:|---|---|
| before | 12.2 s | 128 | 107.9 | 66 / 61 | coherent English about bicycle gears, cut off at 128 tokens |
| after | 14.0 s | 128 | 102.8 | 68 / 62 | coherent English about bicycle gears, cut off at 128 tokens |

The garbage multilingual tokens were not reproduced on this P2P pair. The before binary already copies every MTP row. Full text is in `result-before-sample.json` and `result-after-sample.json`. These two tok/s figures are single short sampled calls, not the greedy median below.

## Determinism and decode speed

After binary only. `--deterministic --suffix-draft 0`, temperature 0, seed 1, 384 tokens. Same three prompts as the 2026-12-11 receipt. One warmup, then 5 repeats of prose, code, and count. Two fresh server starts (`after-det`, `after-det-b`). Startup 12.0 s each.

Log on both starts: `deterministic mode ON`, placement `source=deterministic`, `cost=1.00,1.00`, `adapt=off`, `adapt_swaps=0`.

30 of 30 completions are byte-identical across the two starts. sha256:

- prose `e8dc8ec10e57fca4e757b9aa4ab9fd068b9379e424074b50eeca141454e474a9`
- code `3c58f24596a8d2bece2a855d025a8e3f431f11e47fd5081b76cb58933ac60ba4`
- count `997f4139420fe680e82cbd80282e75b24a521cbb77e4331c3b1fbde486b1ab67`

| Start | n | median tok/s | min | max |
|---|---:|---:|---:|---:|
| after-det | 15 | 115.1 | 94.1 | 121.0 |
| after-det-b | 15 | 114.5 | 95.5 | 119.8 |

The 2026-12-11 receipt median for deterministic EP2 with MTP on was 120.0 tok/s (range 100.9 to 123.5) on an older tree. This binary is that fix replayed onto current main, so the gap is the whole tree move, not the logit gather by itself. Sorted central pair of all 30 rates: 114.6 and 115.1.

## Production

`llama-qwen4.service` stopped at 2026-12-21T06:30:09-08:00. `bench-gpu free --resume` at 06:33:39. By 06:33:51, `http://10.0.0.20:8040/health` reported `"loaded": true` (bench-gpu printed that body). A later check of the same URL still reported loaded true, owner `serving qwen4`. The harness probe of `127.0.0.1:8040` failed because the service listens on `10.0.0.20`. Downtime about 3 min 42 s. No reboot. The 60 minute watchdog was killed after the free, so it did not run.
