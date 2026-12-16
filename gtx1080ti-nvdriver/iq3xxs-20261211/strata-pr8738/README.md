# Strata PR #8738 on the bench (GTX 1080 Ti, sm_61): test results and draft comment

Tested 2026-12-11 (17:40-19:08 PST) on cha0tikbench. NOTHING WAS POSTED. Home 1 reviews and posts.
Raw data: `/home/dino/work/strata-8738/` (`out/` main sessions, `out2/` identity, `out3/` needles, `logs/` engine logs, `analysis.txt`, `native_i8_parity.out`, `native_expert_down_ref_test.out`, `driver*.sh`, `tclient.py`, `tid.py`).

## Headlines
1. Fresh prefill on GSQ-RCO IQ3_XXS rose +24.7% to +27.9% (4.4K and 17K prompts, 1 and 2 cards). That is positive but below his +28.8% to +37.7% on dual TITAN Xp.
2. Decode is unchanged: every difference is within +/-2%, inside the run-to-run spread.
3. Layer count: 0 of 40 on `native_expert_i8` (A) goes to 40 of 40, 100.00% of routed entries (B). This matches his log line.
4. His `native_i8_parity` passes on our card ("all ok"), and `native_expert_down_ref_test` shows 0 failures.
5. **Our decode one-liner (`c473bd861`) is not needed on his base.** `7f7dda380` already carries formats 16, 17, 19, 22 and 29 in `STRATA_D_FMTS`. The cherry-pick conflicts, and the base side already has the formats. Our `iq3xxs-native` branch was cut from v0.2.28, which is older. So arm C (PR alone) is the same as arm B, and was not run separately. A and B both load GSQ-RCO IQ3_XXS natively.
6. Greedy-output identity A vs B: identical on short prompts, **different wording on 4.4K and 17K prompts** (details below). This is not a failure, but it is a difference the PR text does not mention.

## Results table (medians; all individual runs in the second table)
Model: ISTA-DASLab Qwen4-35B-A3B GSQ-RCO IQ3_XXS. Prefill is `timings.prompt_per_second` from a fresh prompt (unique 8-char tag first, so the prompt cache cannot help; `cache_n` = 0 in every run). Decode is the LMX canonical prompts `reasoning-v1` and `code-v1` (384 out tokens, median of 3 iterations per round, dry-run only).

| Cards | Metric | A: base 7f7dda380 | B: PR 2ea93e7db | B vs A |
|---|---|---|---|---|
| 1 (card 1) | prefill 4.4K (4,431 tok) | 677.9 tok/s | 845.3 tok/s | **+24.7%** |
| 1 | prefill ~17K (17,382 tok) | 733.3 | 924.2 | **+26.0%** |
| 1 | decode reasoning-v1 | 89.6 tok/s | 90.8 | +1.3% (noise) |
| 1 | decode code-v1 | 79.3 | 77.7 | -2.0% (noise) |
| 2 (cards 0+1, layer split) | prefill 4.4K | 695.2 | 889.2 | **+27.9%** |
| 2 | prefill ~17K | 1084.0 | 1365.1 | **+25.9%** |
| 2 | decode reasoning-v1 | 99.3 | 98.2 | -1.1% (noise) |
| 2 | decode code-v1 | 84.2 | 85.3 | +1.3% (noise) |
| both | layers on `native_expert_i8` (`STRATA_I8_COUNT=1`) | 0 of 40 (0.00%) | 40 of 40 (100.00%) | |

Every individual run (3 rounds, interleaved; 2 prefill runs per length per round, so 6 runs each):

| Cards | Arm | 4.4K prefill tok/s | ~17K prefill tok/s | decode reasoning-v1 (r1, r2, r3) | decode code-v1 (r1, r2, r3) |
|---|---|---|---|---|---|
| 1 | A | 677.1, 680.8, 678.6, 680.2, 671.5, 673.2 | 733.5, 736.3, 730.5, 736.2, 733.0, 733.1 | 92.3, 89.6, 89.3 | 74.9, 79.5, 79.3 |
| 1 | B | 845.7, 846.0, 841.0, 846.8, 842.2, 844.9 | 921.2, 925.2, 922.5, 925.1, 924.1, 924.3 | 89.4, 90.8, 92.2 | 77.7, 77.3, 79.2 |
| 2 | A | 695.5, 696.9, 689.6, 694.9, 693.3, 699.7 | 1081.1, 1086.9, 1082.2, 1085.8, 1079.5, 1087.6 | 98.0, 101.0, 99.3* | 84.2, 84.1, 85.3* |
| 2 | B | 884.9, 888.0, 889.3, 893.2, 889.1, 893.8 | 1358.1, 1358.5, 1367.5, 1367.5, 1362.7, 1373.1 | 101.5, 98.1, 98.2* | 85.4, 85.2, 85.3* |

\* 2-card round 3 decode comes from a re-run (see Failed). The first round-3 attempt gave reasoning-v1 97.4 (A) and 96.4 (B) before it aborted.

Session order (interleaved): r1 A,B (1 card), A,B (2 cards); r2 B,A, B,A; r3 A,B, A,B. Prefill spread within an arm is below 1.5%, so the +25% to +28% gap is far outside it.

Engine log lines (from `logs/engine_t8738_*_r1.log`):
- A: `prompt kernels: every chunk runs 40 of 40 layers on the FP16 path.` and `on native_expert_i8 0 (0.00 %)`.
- B: `every chunk runs 40 of 40 layers on the int8 kernels.` and `on native_expert_i8 1310720 (100.00 %)` on 1 card. On 2 cards the walk counts 60 layer-visits (the layer split revisits some layers) and still reports 100.00%.
- The expert cache is identical in both arms: 4,719 slots on 1 card and 5,120 on 2 cards, out of 10,240 (40 layers x 256). The rest runs from host RAM. VRAM free, slot counts and decode are unchanged by the PR. Peak VRAM from the LMX sampler: 10.44 GB on 1 card, 18.7 GB on 2 cards, the same in both arms.

## Greedy output identity (A vs B)
- MTP on (the production-like config used for the table): no A/B comparison is possible. Even A vs A differs between rounds, because the drafter's accept pattern varies (SHAs differ for all three prompts across rounds in both arms). So I used a second config for identity.
- No MTP drafter (`--mtp` removed; `--spec 2` kept, because native packs require it), 1 card, temperature 0, seed 1, 2 sessions per arm (`out2/`):

| Prompt | A1 | A2 | B1 | B2 | A = B? |
|---|---|---|---|---|---|
| chat (41 tok in, 160 out) | ab392de9 | ab392de9 | ab392de9 | ab392de9 | identical |
| code (52 in, 160 out) | 3665ec66 | 3665ec66 | 3665ec66 | 3665ec66 | identical |
| math (68 in, 160 out) | afda88bc | afda88bc | afda88bc | afda88bc | identical |
| hamlet (47 in, 160 out) | b6df4063 | b6df4063 | b6df4063 | b6df4063 | identical |
| 4.4K summarize (64 out) | 42012015 | 42012015 | 688d108d | 688d108d | **different** |
| 17K summarize (64 out) | 4e3261f6 | 4e3261f6 | b98f8333 | 0d603156 | **different** (B1 also differs from B2) |

- The long-prompt differences are different wording of an equally correct one-sentence summary (for example "each numbered section follows an identical template ..." vs "a quick brown fox numbered 1 through 111 jumps over a lazy dog ..."). Text is in `out2/*.jsonl`. This is expected when prefill numerics change (int8 activations instead of FP16 in the expert matmuls), and the PR's byte-identical claim is only for UD-IQ4_XS. B was not repeatable at 17K (B1 != B2); A was. I did not investigate why.
- Needle recall (`terminal/tools/needle_bench.py`, 1 card, MTP on, lengths 4k and 16k = 3.5K and 14.1K actual tokens, depths 10/50/90): **A 6 of 6, B 6 of 6** found (`out3/`).

## Passed / failed / not run

**Passed**
- Build, both arms, our exact flags: `cmake -S engine -B build-q4lite -G "Unix Makefiles" -DCMAKE_BUILD_TYPE=Release -DSTRATA_ENABLE_CUDA=ON -DSTRATA_NATIVE_EXPERTS=ON -DSTRATA_BUILD_TESTS=OFF -DSTRATA_EXPERIMENTAL_SM60=ON -DCMAKE_CUDA_ARCHITECTURES=61 -DSTRATA_GEOMETRY=q4_lite` with gcc-14, nvcc 12.9.86, then `cmake --build build-q4lite --target strata -j 8`. EXIT 0 for A and B (logs `build-A.log`, `build-B.log` on the bench, `~/engines/strata-pr/t8738/`).
- Build with tests ON (B only, `build-tests`): targets `native_i8_parity` and `native_expert_down_ref_test`. EXIT 0.
- `native_i8_parity` on GTX 1080 Ti (sm_61, run through `rmapi_namespace_launcher`, device 0 = card 0): exit 0, `native_i8_parity: all ok`, 115 `ok` lines, 0 failures, 0 skipped. All five waves run. The fifth wave at 2048x512, worst relative RMS vs grouped, matches the PR text digit for digit:
  - IQ2_XXS/IQ2_XXS 2.189e-03
  - IQ2_XS/IQ2_XS 2.622e-03
  - IQ3_XXS/IQ3_XXS 2.450e-03
  - IQ3_S/IQ3_S 2.007e-03
  - IQ2_S/IQ2_S 2.282e-03
  - IQ3_S/IQ4_XS 2.109e-03
  - IQ1_S/IQ2_XXS 2.334e-03
  - IQ1_M/IQ3_S 2.157e-03
- `native_expert_down_ref_test` on the same card: `native_expert_down_ref_test: 0 failures`, exit 0.
- Layer count: 40 of 40 (100.00% of routed entries) on `native_expert_i8` in B, 0 of 40 in A.
- Fresh prefill +24.7% to +27.9% (table above), 3 rounds, interleaved, same day, same settings.
- Decode unchanged within noise (table above).
- No new `Xid`, `NVRM` or wedge lines in dmesg in any session. `CUDA OK` after each of the 14 sessions. Max temperature 74 C, max power 300 W per card. 0 server errors (`error_word=0 err_all_nan=0 http500=0`).
- Needles 6 of 6 for each arm (3.5K and 14.1K tokens).

**Failed / did not go as planned**
- First 2-card round-3 decode attempt: the LMX dry-run POST to localmaxxing.com timed out (`TimeoutError: The read operation timed out`) in `lmx-submit.py`, which aborted the script after reasoning-v1. The code-v1 value was never produced. The prefill and identity data of that session are fine. I re-ran 2-card round 3 for decode as `r3b` (B) and `r3c` (A). Both reruns completed. Nothing was submitted.
- A first attempt at the identity config (`--spec 0`) never became healthy, because native packs require `--spec >= 2` (`strata generate: ... it needs --native SHARD1, --spec T (T >= 2)`). I stopped it, kept `--spec 2` and removed only `--mtp`. A concurrent launch of two of my own drivers overlapped briefly. I stopped both, confirmed `CUDA OK`, and re-ran the affected sessions. The data used in this report comes only from clean runs.
- Greedy output with MTP on is not reproducible even within one arm (not a PR defect). Identity at 4.4K and 17K differs between A and B (see above).

**Not run**
- Arm C (PR alone, without our decode change): collapses into B, because our change is already in his base. No separate run.
- Our one-line decode change on his base: it conflicts, and its content is already upstream, so it was not applied. Prior evidence for it is on the older v0.2.28 branch only.
- `python tools/check` and the other CI steps: we made no code change, so there is nothing of ours to gate. His CI results are his own.
- CUDA sm_70 / sm_75 / sm_80+, AMD HIP, SYCL and Metal execution: bench has only sm_61 cards. No other backend was compiled here (we built only CUDA arch 61, `q4_lite`).
- `flash_next` geometry (n_ff 640) and non-`q4_lite` builds.
- UD-IQ3_S, UD-IQ4_NL and UD-IQ4_XS: already covered by our earlier comment (12-09, v0.2.29 + his two commits, 1 card). Not repeated.
- Contexts above 17K and above 32K. His 39K and 78K points are not reproduced here.
- His `--prefill 2048 --prefill-pipe 700 --vram-reserve-mib 512 --spec 2 --kv int8` settings: we used our standard `--prefill 4096`, MTP on, 32K context, so the absolute numbers are not comparable with his.
- Power limit: not changed, so default board power. Clocks were not captured per run.
- Why B's 17K output varies between runs: not investigated.

## Environment
- Host: cha0tikbench, ASUS PRIME Z390-A, Intel i7-9700K (AVX2, no AVX-512; the engine reports `CPU expert kernels: AVX-2`), 46 GB RAM, Kingston NV3 NVMe, openSUSE Tumbleweed, kernel 7.3.6-2-default.
- GPUs: 2x GTX 1080 Ti 11 GB (GP102, sm_61), PCIe 3.0 x8/x8. Driver: our `nvidia_rs` (nvdriver, reserve-neon `c47cf337`), not the stock NVIDIA driver (the engine's PCIe probe reported 6.3 GB/s host to device). 1-card runs used card 1 only (`gpu: [1]`); 2-card runs used both with `layer_split auto`.
- Toolchain: CUDA 12.9.86, gcc/g++ 14.4.0, CMake via `-G "Unix Makefiles"`, `-DSTRATA_GEOMETRY=q4_lite`, arch 61.
- Revisions (separate `git worktree`s in `~/engines/strata-pr/t8738/`, never touching `~/engines/strata/build-q4lite` or `strata-data/iqnl`):
  - A = `7f7dda380ce302f21439c5ad7f94d854f6048afd` (his base, "qwen4: GSQ-RCO through the Terminal only until Strata app 0.2.29", engine 0.1.76).
  - B = `2ea93e7dbdf71fe22aeaf211ac383d27c565b6af` (PR head: `ab517c73b` + `2ea93e7db`).
  - A is an ancestor of B. `git diff --stat A B` shows 3 files, +19/-6.
- Model: `ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF` IQ3_XXS, files `/home/dino/llama/models/qwen4-gsq-rco/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-0000{1,2}-of-00002.gguf` (shard 2 used as the PLE file), pack `/home/dino/engines/strata-data/gsq-iq3xxs/` (`pack-trunk40`, `trunk40.gguf`, `expert-profile-40x256.bin`, `mtp-rt`). HF revision not recorded here (files on the bench from the 12-11 download; `sha.txt` is in the model folder).
- Server config for every session (identical except `exe`, `gpu` and the log path): `args = --pack .../pack-trunk40 --native .../trunk40.gguf --native-dense-gguf .../trunk40.gguf --ple-gguf <shard2> --expert-profile .../expert-profile-40x256.bin --expert-cache auto --prefill 4096 --max-context 32768 --kv int8 --spec 2 --vram-reserve-mib 512 --mtp .../mtp-rt`; env `CUDA_DEVICE_ORDER=PCI_BUS_ID STRATA_NO_ARENA_THP=1 STRATA_PLE_AUTO_RAM=0 STRATA_I8_COUNT=1`. The generated configs are `cfg-t8738_*.json` in `~/engines/strata-pr/t8738/` on the bench. The launch line is in `cmds/`.
- Launch: `env -C ~/engines/strata-pr/t8738/<A|B>/terminal PYTHONNOUSERSITE=1 ~/engines/strata-venv/bin/python -m serve.server --engine strata --host 127.0.0.1 --port 8099 --no-api-key --offline --config <cfg>`, run through `rmapi_namespace_launcher.py` with both cards exposed.
- Measurement commands (all from `/home/dino/work/strata-8738/`):
  - `driver.sh`: 12 interleaved sessions, each started fresh (about 12 s to healthy). Per session: `tclient.py` (a discarded 4.4K warm-up, then 2 fresh 4.4K and 2 fresh ~17K requests, `max_tokens 8`, temperature 0), then `python3 ~/work/lmx/lmx-submit.py --base-url http://127.0.0.1:18099 --hardware-profile bench-1x|bench-2x --hf-id unsloth/Qwen4-35B-A3B-GGUF --quantization GSQ-RCO-IQ3_XXS --engine-name strata --engine-version 0.1.76 --engine-commit <sha> --kv-dtype int8 --spec mtp --spec-num-tokens 2 --mtp-layers 1 --spec-depth-observed ...` (no `--submit`; the default is dry-run).
  - `driver2.sh` (identity, `tid.py`), `driver4.sh` (2-card r3c rerun), `driver3.sh` (2-card r3b rerun), `driver5.sh` (needle_bench: `--lengths 4k,16k --depths 10,50,90`).
  - `python3 analyze.py` builds the tables.
- GPU hand-off: `bench-gpu take claude strata-8738-test` at 17:40, `bench-gpu free --resume` at 19:08, then `bash ~/engines/verify.sh` returned HTTP 200 and `~/GPU_OWNER` reads "serving qwen4 on strata (card 1, port 8040)".
- Note for Home 1: our account already posted a comment on #8738 on 12-09 (UD-IQ3_S and UD-IQ4_NL on 1 card, v0.2.29 + his two commits, about +17%). The draft below is new evidence on his headline model and on 2 cards. It does not repeat that comment.

## Rules (CONTRIBUTING.md, AGENTS.md, docs/COMMUNITY_BENCHMARKS.md) and how each is met
| Rule | How it is met |
|---|---|
| Search issues and PRs first; add new evidence to an existing thread | Posted into #8738 (his thread) itself. His own comments, our earlier 12-09 comment and the AMD reports were read first. No new PR or issue. |
| Read AGENTS.md and the docs for the component | AGENTS.md and COMMUNITY_BENCHMARKS.md read in full from the bench checkout. |
| Title area prefix | Not applicable to a comment. We open no issue or PR. |
| "Show the validation you actually performed": exact commands, revision, environment, outcomes; passed / failed / not run kept separate | The comment has Passed, Failed and Not run lists, with commands, both full SHAs and the environment. Raw logs are available on request (not attached in the comment). |
| A CI run on a different revision is not validation | We built and ran his exact head `2ea93e7db` on his exact base `7f7dda380`. We do not cite his CI results as ours. |
| Hardware execution reported separately from compilation | Compilation (EXIT 0), parity tests and model runs are listed apart. |
| Performance claims: before/after on the same hardware and workload, every changed setting identified; keep individual runs, failures and variability | Both arms ran back to back on the same day, with identical settings; every run is in the comment, plus the failed LMX dry-run and its re-run. |
| Community guide: compare against a same-day run of the build you test; at least 3 runs; medians and ranges | A and B interleaved over 3 rounds, with 6 prefill runs per length per arm and 3 decode rounds. |
| Separate fresh vs reused prompt tokens | Every prompt starts with a unique tag, and `cache_n` = 0 in all runs. |
| Prompt, decode, TTFT kept separate; do not divide tokens by total time | Prefill uses the engine's `prompt_per_second` and decode the LMX tok/s. TTFT is not reported in the comment. |
| Record hardware, software, model, settings, workload | See Environment. The comment carries the short form. |
| Do not claim untested compatibility | Not-run list names other GPUs, HIP/SYCL/Metal, contexts above 17K and our deviation from his flags. |
| Never submit fabricated or unchecked numbers; do not copy claims | All numbers are from our runs. His numbers are quoted only as his, for comparison. |
| Do not present an agent's confidence or another model's approval as validation | The comment says what was run and observed. It makes no claim of agent review. |
| One problem per PR; scope agreement | Not applicable. We change nothing in his PR. |
| New features opt-in; default path byte-identical | We checked his stated default-path claim only in part (short prompts identical, long prompts differ for this model). We state exactly that and make no claim about other models. |
| Honest limits | The comment lists them, including that our numbers sit below his range. |

