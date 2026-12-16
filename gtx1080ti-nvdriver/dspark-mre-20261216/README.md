# DSpark-MRE drafter on DeepSeek V4.1 Flash 1214, two GTX 1080 Ti -- 2026-12-16

**Question:** does MicaQuant's compressed DSpark drafter, [DeepSeek-V4.1-Flash-1214-DSpark-MRE](https://huggingface.co/MicaQuant/DeepSeek-V4.1-Flash-1214-DSpark-MRE) (IQ2_XXS experts, 4.14 GB, MIT), make DeepSeek-V4.1-Flash-1214 decode faster than no drafter on our bench? We said on X we would test it and post the numbers either way.

**Answer:** no, not on this box with these settings. Median of three runs each, warm vs warm:

| Arm | Decode tok/s (median) | Prompt tok/s (median) | Drafts accepted |
|---|---:|---:|---|
| A, no drafter | **9.34** | 42.11 | - |
| B, official DSpark Q8_0 | **7.00** | 40.60 | 96 of 142 (68%) |
| C, DSpark-MRE IQ2_XXS | **7.46** | 41.41 | 94 of 148 (64%) |

- Both drafters are slower than no drafter, by 25% (official) and 20% (MRE). That held in all three rounds and is larger than the run-to-run noise we have measured on this setup (6-20%).
- MRE beat the official drafter in all three rounds (+6%, +1%, +14%; median +6.6%). That gap is inside our noise, so we read it as "MRE is at least as fast as the official drafter here, maybe a little faster", not as a measured win.
- With a drafter the greedy output is not the same as without one (details below). The same is true for the official drafter, and the no-drafter output itself changed once between runs, so we do not count this against the MRE.

Thanks to MicaQuant for the quant and for the clear model card. Their own numbers are on a 16 GB RTX 5070 Ti with 96 GB of RAM and their tuned settings; ours are two 11 GB Pascal cards, 64 GB of RAM and the engine's defaults, so this is not a check of their results.

## Setup
- Box: 2x GTX 1080 Ti (11 GB each), PCIe 3.0 x8/x8, i7-9700K, 64 GB DDR4-2933 (62 GB usable), Kingston NV3 NVMe, openSUSE Tumbleweed. nvdriver production build (`nvidia_rs.ko`) with NVIDIA's 580.178.04 userspace, CUDA 12.9. The production driver was not touched.
- Model: the same 1214 pack as [../deepseek-v41-flash-20261214/](../deepseek-v41-flash-20261214/): AtomicChat's DeepSeek-V4.1-Flash-1214 GSQ-RCO IQ2_XXS, pruned by us to 192 routed experts per layer, plus the 110 GB Engram shard.
- Engine: Strata v0.2.13's DeepSeek engine, our sm_61 `__ldg()` build, binary sha256 `e87815c3...a2586441` (the same binary as the 12-15 runs, see [../deepseek-v41-flash-20261214/logs-1215-48g/binaries.sha256](../deepseek-v41-flash-20261214/logs-1215-48g/binaries.sha256)). No engine code was changed for this test.
- Drafters:
  - official: `dspark-DeepSeek-V4.1-Flash-1214-Q8_0.gguf` (7,976,914,912 bytes), already in the 1214 pack.
  - MRE: `DeepSeek-V4.1-Flash-1214-DSpark-MRE-IQ2_XXS.gguf`, 4,139,505,728 bytes, sha256 `7e530a859c04fc5bbfd2854034a78b083ff289bc47fad6045c04cd7323318942`, matches the repo's SHA256SUMS.txt ([drafter-sha256-check.txt](drafter-sha256-check.txt)). Downloaded from Hugging Face commit `c9247319`.
- How the MRE was attached: this engine takes the drafter at pack time (`pack_gguf.py --dspark-gguf`), not at run time. We built a second pack, `pack-1214-mre`, with the 1214 pack's own command and only `--dspark-gguf` changed ([pack-1214-mre.cmd](pack-1214-mre.cmd)). The two packs differ only in the drafter file line and the drafter tensors' types (official: 1152 MXFP4 + 46 Q8_0; MRE: 1152 IQ2_XXS + 37 Q6_K + 9 Q8_0); `ds4.txt`, tokenizer and Engram table are identical ([pack-diff.txt](pack-diff.txt)). The engine loaded and ran the IQ2_XXS drafter without errors.
- Run flags, all arms: `--max-context 4096 --gpus 0,1 --cpu-threads 7 --ssd-cache 48`, plus `--dspark on` for B and C. Engine defaults for everything else, including the draft confidence threshold. MicaQuant's card recommends `--dspark-conf 0.12` and several environment variables (`DS4_DRAFT_VRAM`, `DS4_MARKOV_Q8`, `MAYA_DS4_DSPARK_CUM`) for their engine; we did not try them here, for either drafter.

## Method
Script: [run.sh](run.sh), based on the 12-15 64 GB [run.sh](../deepseek-v41-flash-20261214/logs-1215-64g/run.sh): same root launcher (`rmapi_namespace_launcher.py`), same 389-token prompt and 200 greedy tokens ([speed-ids.py](speed-ids.py) is `speed.py` plus saving all 200 generated ids, so outputs can be compared).

- Production Qwen4 was stopped with `bench-gpu take` and restarted at the end; the run log ends with its health check.
- Every run, the warm-up included, started from the same expert-profile snapshot (the one used on 12-15), copied into the pack right before the run. So every arm starts with the same 36.3 GB of experts in the RAM store.
- One warm-up run (no drafter), then A B C A B C A B C, so drift from page cache or heat hits all arms.
- btrfs corruption counter and dmesg csum lines checked after every run (10 and 0 before, 10 and 0 after every run; the dmesg count is 0 because the bench rebooted overnight, 10 is the historical record from the 64 GB first boot). No timeout, no wedge.
- First attempt failed before the GPUs were used: the copied speed script found its imports through `Path.home()`, which is `/root` under the launcher (the same mistake as on 12-15). Fixed to the working directory and rerun; that attempt's log is in [attempt1/](attempt1/).

## All runs
Numbers are the engine's own `prompt:`, `decode:`, `dspark:` and `store:` lines ([run.log](run.log), full logs in [logs/](logs/)). "In RAM" is the share of CPU-lane experts found in the RAM store.

| Run | Prompt tok/s | Decode tok/s | Drafts offered / accepted | In RAM | Misses per token | Wall s |
|---|---:|---:|---|---:|---:|---:|
| warm-up, A | 38.73 | 7.71 | - | 97.2% | 3.0 | 63.0 |
| r1 A, no drafter | 41.59 | 8.40 | - | 97.2% | 3.0 | 55.7 |
| r1 B, official | 40.07 | 7.00 | 142 / 96 | 96.6% | 4.6 | 61.2 |
| r1 C, MRE | 41.41 | 7.42 | 148 / 94 | 96.6% | 4.0 | 58.0 |
| r2 A, no drafter | 42.11 | 9.37 | - | 97.2% | 3.0 | 51.0 |
| r2 B, official | 40.60 | 7.39 | 142 / 96 | 96.6% | 4.6 | 57.8 |
| r2 C, MRE | 41.36 | 7.46 | 148 / 94 | 96.6% | 4.0 | 56.8 |
| r3 A, no drafter | 42.14 | 9.34 | - | 97.2% | 3.0 | 50.9 |
| r3 B, official | 40.78 | 6.71 | 142 / 96 | 96.6% | 4.6 | 60.6 |
| r3 C, MRE | 41.89 | 7.67 | 148 / 94 | 96.6% | 4.0 | 56.5 |
| **median A** | **42.11** | **9.34** | | | | |
| **median B** | **40.60** | **7.00** | 68% | | | |
| **median C** | **41.41** | **7.46** | 64% | | | |

Other counters, identical in all three rounds of each arm:
- Tokens per draft round: B 1.94 (103 rounds), C 1.90 (105 rounds). Drafting time per round: B 14.3-15.8 ms, C 11.0 ms.
- CPU-lane expert calls for 200 tokens: A 47,760, B 62,490, C 64,725. Disk and RAM reads per token: A 26.0 MB, B 40.0 MB, C 34.7 MB. The MRE's experts are half the size, so it reads less per token than the official drafter even though it touches a few more experts.
- What varied run to run is how long the CPU lane waited for those reads (A 13.4, 6.2, 6.3 ms a token; B 8.9, 2.8, 12.1; C 9.6, 9.7, 8.5), which tracks most of the decode spread.

The no-drafter arm got faster after round 1 (7.71 warm-up, 8.40, then 9.37 and 9.34), above the 7.81 / 8.27 we measured on 12-15 with the same binary and snapshot. The 12-15 numbers were single runs; we take this as more of the same cache-state spread, not a change.

## Does the drafter change the output?
It should not with greedy decoding: the main model checks every drafted token. Comparing the 200 generated ids ([ids/](ids/), with decoded text):

- Within each arm the three measured runs are token-identical.
- A vs C (MRE): the same for the first 25 tokens, then different. A vs B (official): different from token 8.
- The no-drafter arm itself changed once: the warm-up run and the three measured A runs split at token 25. The MRE run matches the warm-up's first 36 tokens.
- All outputs are sensible answers to the prompt; they differ in wording and structure, e.g. A writes "the **instruction cycle**: **fetch → decode → execute → memory access → write-back**", the warm-up writes "the **instruction cycle** (or "read–modify–execute" cycle)" and the MRE "the **instruction cycle** (or "read–modify–execute" loop)".

Our reading: the engine's greedy output on this box depends on more than the prompt. A drafter changes how tokens are computed (a verify window of several tokens instead of one, and which experts sit on the GPU or the CPU), and near-tied logits then flip. MicaQuant's card describes the same GPU-vs-CPU-lane rounding drift. We have not traced which step causes it here, so this is a reading, not a finding. It is not specific to the MRE: the official drafter diverges earlier.

## Conclusion
On two GTX 1080 Tis with 64 GB of RAM, this 1214 pack and Strata's DeepSeek engine at its default settings, DSpark does not pay for itself with either drafter: no drafter 9.34 tok/s, official 7.00, MRE 7.46 (medians of three interleaved warm runs). The MRE is at least as fast as the official drafter at half the size and close to the same acceptance (64% vs 68%), which fits MicaQuant's description. Its expected gains come from VRAM headroom on a 16 GB card; here, with 11 GB cards and most experts in system RAM, the drafter's extra expert reads cost more than the 1.9 tokens a round save.

Not tested: MicaQuant's recommended threshold and environment settings, longer outputs, other prompts, temperature above 0. Three runs per arm on one prompt; differences under about 20% between single runs are not findings on this box.

## Files
- [run.sh](run.sh), [speed-ids.py](speed-ids.py), [pack-1214-mre.cmd](pack-1214-mre.cmd) -- script, speed script, pack command
- [run.log](run.log) -- the run as it happened, with safety checks and the production health check at the end
- [logs/](logs/) -- full engine logs per run; [ids/](ids/) -- generated ids and decoded text per run
- [pack-diff.txt](pack-diff.txt), [drafter-sha256-check.txt](drafter-sha256-check.txt), [csum-baseline.txt](csum-baseline.txt), [free-start.txt](free-start.txt), [free-during.log](free-during.log)
- [attempt1/](attempt1/) -- the failed first attempt (import path), before any GPU work

Paths are the bench's own (`/home/dino/...`); the LAN address in health-check lines is replaced with `<lan-ip>`. The drafter itself is not included; get it from MicaQuant's Hugging Face repo.
