# Strata 0.2.37 on 2x GTX 1080 Ti (Qwen4 UD-IQ4_NL)

Measured 2026-12-21 evening America/Los_Angeles (UTC date 2026-12-22) on cha0tikbench. Box: i7-9700K, 62 GB RAM, no AVX-512, two EVGA GTX 1080 Ti 11 GB, PCIe 3.0 x8/x8, nvidia_rs 0.4.0. Greedy output on this CPU is coherent language, not a byte match to an AVX-512 machine.

Release: Niko1221/Strata v0.2.37 (2026-12-21 18:16 UTC). Isolated tree `~/engines/strata-0237/` on the bench. Engine binary reports `strata 0.1.89`, CUDA 12.9 fat build, archs `60;61;70;75;80;86;120;89`, so sm_61 is in the release binary. sha256 `bd54eb7a921b7cad3471e3f8527338870cc56d55d9d09c7ac35f5d03a7586181`. Control tree VERSION 0.1.89, COMMIT `7c98495a367b22cd968bb46f0a474058dbaf377b`. `install.sh` was not run. `strata update` was not run. The production binary was not replaced.

Production binary, before and after every take: `/home/dino/engines/strata/build-q4lite/strata`, sha256 `a981ab20644b737425918563e9b3bbb8d1663a2043547db4b5c00aa124d48459`. After the last restore the live process exe was that same path. `llama-qwen4.service` and `qwen4-play.service` were active. `http://10.0.0.20:8040/health` returned `"loaded": true`. `http://10.0.0.20:8041/health` returned `{"status":"ok"}`.

## Result

Same model as the daily server: Qwen4-35B-A3B UD-IQ4_NL, pack `strata-data/iqnl/pack-trunk40`, native `trunk40.gguf`, int8 KV, context 131072. Decode is the median of five greedy generations of 256 tokens after one discarded 16-token warmup. Prefill is one cold prompt at 4096, 16384, and 32768 tokens (`reused=0` on every one). tok/s is the engine `DONE` line: generated / decode_ms, and prompt tokens read / prompt_ms.

| run | decode median tok/s | prefill 4096 | prefill 16384 | prefill 32768 | VRAM at load | draft accept |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| 0.2.37 one card, MTP on | 71.961 | 898.99 | 974.51 | 959.13 | 10496 MiB on 02:00.0, 0 MiB on 01:00.0 | 538/753 (71.4%) |
| 0.2.37 one card, MTP sidecar omitted | 55.428 | 892.43 | 979.67 | 966.25 | 10496 MiB on 02:00.0 | 34/89 (38.2%) |
| 0.2.37 two cards, `--layer-split auto`, MTP on | 82.299 | 866.86 | 1179.45 | 1387.46 | 10438 MiB on 01:00.0 and 10342 MiB on 02:00.0 | 529/766 (69.1%) |
| Production 2026-12-18, one card | 61.95 | 878.8 at 3967 tokens | | | card 1, int8 KV, ctx 131072 | about 74% |

The five one-card MTP decode rates were 71.961, 76.888, 69.703, 73.487, 71.399. The five without the MTP sidecar were 40.408, 55.191, 55.578, 56.913, 55.428. The five two-card rates were 82.299, 82.877, 78.475, 85.296, 82.267.

Production numbers are from `gtx1080ti-nvdriver/qwen4-daily-receipt-20261218/`: 14 requests, temperature 0.7, median decode 61.95 tok/s, three prefills of 3967 tokens at 877.6 / 878.8 / 893.8 (median 878.8). This run is greedy, five generations of 256, and `--prefill auto` (engine cap 8192) where that daily server used a 4096 prefill chunk. Both passed `--spec 2`. The 0.1.89 engine's own INFO line still printed `spec=4 mtp_max=2`, and it captured verify windows of 1, 2, 3, and 4 tokens. Read the 72.0 vs 61.95 gap with those method differences in view.

0.2.36 receipts `549c164` and `42c1152`, and `strata-10548-retest-20261221`, are NemoChonk Compact on this same box. They are a different model and a different engine binary. They are not a before/after for these Qwen4 tok/s.

## What the engine did on its own

No `STRATA_*` variable was set. The launcher is `sudo -n`, which resets the environment. `LD_LIBRARY_PATH` was not set. The binary's RUNPATH is `$ORIGIN`.

The log, one card, MTP on:

- `sm_61 PASCAL_GP102: 10 exact speed switches on by default` (ADAPT_LAG, SIDE_MIXER, B6_MMVQ_ROWS, GR_UP75, Q80_ROWS1, EXP_MODE, LFUSE, PLE_COMPACT, PASCAL_DP4A, DQ_FAST).
- PLE table 10.7 GiB, `--ple-io ram` chosen by the residency policy because 60.4 GiB of RAM was free.
- KV int8, `kv_resident=16384` of 131072 on one card. The two-card INFO line printed `kv_resident=0`.
- Expert cache auto: 4774 MiB / 2809 of 10240 slots with MTP loaded, 6736 MiB / 3963 slots with the sidecar omitted, 12752 MiB / 7547 slots across both cards.
- Low-VRAM automatic reserve 550 MiB. `--vram-reserve-mib` was not passed.
- CpuMoeMissPool active. Two-card PCIe probe 6.0 GB/s on each card, `pcie_frac` 0.10.
- MTP draft layer loaded, 1955 MiB one card and 2070 MiB on the split. `mtp-rt/draft_vocab.bin` is missing. The engine logged `cannot open` and kept going.

`--expert-cache auto` is a flag. The flag's default is 0, which keeps every expert on the CPU. `auto` is what a real GPU run uses. It is not an environment variable.

`--gpu 1` is the production card. The namespace exposes both devices, and nvidia-smi index 1 is `0000:02:00.0`. During the one-card runs that card held the VRAM and `0000:01:00.0` stayed at 0 MiB. The engine renames the selected device "GPU 0" in its own log.

Two cards: `--gpu 0,1 --layer-split auto`. The log says layers 0-21 on CUDA0 and layers 22-39 on CUDA1, one hand-off per window. `--peer-pool` does not appear in the v0.2.37 release notes, in `strata --help`, or in this binary. It was not passed.

## DFlash

DFlash 2 was not measured. The release notes describe it as on for the fleet numbers. This binary's help says `--draft` defaults to `mtp`, and `dflash2` needs `--draft-model PACK`. There is no Qwen4 DFlash pack on the box. The project docs put the UI path at sm_75 and above, and sm_61 is Pascal. The on/off arm that was actually run is the MTP sidecar versus omitting `--mtp`.

Omitting `--mtp` still leaves suffix-draft lookup (`lookup=3` in the INFO line). That arm accepted 34 of 89 drafts and decoded at 55.4 tok/s. With the sidecar, acceptance was 71.4% and decode was 72.0 tok/s. Prefill barely moved (899 vs 892 at 4096 tokens). The drafter is a decode effect on this box.

`--spec 0` was not used. The engine refuses this IQ pack unless `--spec` is at least 2.

## Coherence

Every 256-token decode was readable English in the think block. The chat template default is reasoning effort high, so those 256 tokens are the model planning the answer, not the answer itself. First one-card MTP sample, opening: "The user asks to explain why the Pacific Ocean is larger than the Atlantic Ocean. This is a question with a bit of a false premise flavor". The other four samples track the compass, the harbor pilot, strait versus canal, and the lighthouse watch. The no-MTP and two-card samples do the same. Full text is in `run/*.json`.

Every prefill, all three lengths, all three configs, returned exactly `amber-falcon-1863` and then `<|im_end|>` (9 tokens, finish `stop`). The needle sat about 40% of the way through a repeated filler paragraph. The automated word-count flag marked those replies incoherent because the reply is one word. Read as text, they are the passphrase that was asked for.

## Failures

Two takes died in about a second, then production was restored, then the real take ran.

1. 22:02:23 to 22:03:04 (41 s). `--native` was the GGUF path, and `--spec` and `--prefill` were absent. The engine exited: `pack-trunk40 is a native (IQ) pack: it needs --native SHARD1, --spec T (T >= 2) and --prefill CHUNK`. In that sentence `SHARD1` is the help metavar for the path. The path had been passed. The missing pieces were `--spec` and `--prefill`.
2. 22:03:56 to 22:04:29 (33 s). The next take passed the literal `--native SHARD1`. The engine exited: `--native SHARD1: cannot open SHARD1`. That was a bad reading of the metavar.

The measured take passed `--native` as `trunk40.gguf`, `--spec 2`, and `--prefill auto`. Load was 11.0 s, 10.4 s, and 12.7 s for the three configs. No config was retried for OOM. Max temperature across both cards was 66 C. Nothing crossed 85 C. `dmesg` Xid/NVRM extracts before and after are empty (`run/xid-before.txt`, `run/xid-after.txt`).

## Downtime

Production was up between the takes. Down means from `bench-gpu take` until 8041 was ok again.

| window | take | 8040 loaded again | 8041 ok | seconds |
| --- | --- | --- | --- | --- |
| refused, spec/prefill missing | 22:02:23 | 22:02:49 | 22:03:04 | 41 |
| refused, literal SHARD1 | 22:03:56 | 22:04:19 | 22:04:29 | 33 |
| measured run | 22:05:27 | 22:10:03 | 22:10:13 | 287 |

Sum of the three down periods: 361 seconds. The 75-minute watchdog was armed before the measured take and exited on `WINDOW_DONE`. The deadline did not fire. Restore was `bench-gpu free --resume` and then `systemctl --user start qwen4-play`.

## Commands

Namespace launcher, both nodes, then the engine. No environment variables on the engine.

```
sudo -n python3 /home/dino/nvdriver/tools/rmapi_namespace_launcher.py \
  --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 \
  --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:02:00.0 \
  --user 1000:1000 -- \
  /home/dino/engines/strata-0237/engine/strata --serve \
  --pack .../pack-trunk40 \
  --native .../trunk40.gguf \
  --native-dense-gguf .../trunk40.gguf \
  --ple-gguf .../Qwen4-35B-A3B-UD-IQ4_NL-00002-of-00002.gguf \
  --expert-profile .../expert-profile-40x256.bin \
  --expert-cache auto --kv int8 --max-context 131072 \
  --spec 2 --prefill auto \
  --gpu 1 --mtp .../mtp-rt
```

The other two argv files drop `--mtp`, or replace the last flags with `--gpu 0,1 --layer-split auto --mtp .../mtp-rt`. Exact lines: `run/*.argv.txt`. Harness: `harness/`. Protocol: `GEN <n> <comma-separated token ids>` with no sampling keys, so the engine default is greedy. Tokenizer is `control/tools/strata_tokenizer.py` with pre `qwen4` and the pack vocab.

Logs: `run/*.engine.log`, `milestones.log`, `downtime.log`. The two refused takes: `attempt0/`, `attempt1/`.
