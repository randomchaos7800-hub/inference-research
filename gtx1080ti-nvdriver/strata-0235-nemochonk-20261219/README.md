# Official Strata 0.2.35 NemoChonk-Nano-95B-A7B on GTX 1080 Ti vs our 12-17 Pascal hand port (2026-12-19)

Same box as [mistral5-nano-strata-20261217/](../mistral5-nano-strata-20261217/): `cha0tikbench`, 2x EVGA GTX 1080 Ti 11 GB (`sm_61`), i7-9700K, 64 GB DDR4, open-source `nvidia_rs` (nvdriver) kernel driver with the 580.178.04 userspace.

**Credit:** Strata 0.2.35, with the `strata-nemochonk` 0.1.85 engine, the CUDA 12 build that covers GTX 10 cards, the NemoChonk packs and the Hugging Face release, is **Niko's (coldniko, [Niko1221/Strata](https://github.com/Niko1221/Strata)) work.** Our 12-17 port was **not merged**: upstream PR [#10138](https://github.com/Niko1221/Strata/pull/10138) is still open, so the official Pascal support below is Niko's and has nothing to do with our patch.

## Short answer

**The official release runs on our 1080 Tis out of the box, and gets right answers, but on our box it is slower than our hand port: 15.2 tok/s decode by default (37% of our 41.5), 28.4 tok/s with one extra engine flag (68%), 3.3x slower prefill.**

| Decode, empty context, warm cache (median of 5 x 128 tokens) | tok/s | vs our port (41.50) |
|---|--:|--:|
| **Our 12-17 hand port**, 2 cards, AtomicChat MXFP4 GGUF (53.4 GB) | **41.50** (41.44 at `-ub 512`) | 1.00 |
| Official **Compact**, default start, 1 card | 15.25 | 0.37 |
| Official **Ultra**, default start, 1 card | 15.20 | 0.37 |
| Official Compact, default + MTP drafter file (`--dmtp5`) | 13.74 | 0.33 |
| Official Ultra, default + MTP drafter file | 13.03 | 0.31 |
| Official Compact + `--cpu-experts 7` | **28.40** | 0.68 |
| Official Ultra + `--cpu-experts 7` | **26.96** | 0.65 |

- **Official vs our port:** the official engine uses **one** card (VRAM holds about 10% of the experts, the rest sit in pinned RAM). The planner's two-card start (`--peer-device 1`) **exits with code 6 on both packs** on 2x 11 GB (it needs every expert to fit in the two cards). Our port splits layers over both cards and keeps about a third of the experts in VRAM. Prefill at 2,441 tokens is **67.8 tok/s (Compact) / 73.4 (Ultra) vs 226 to 227**, and a cold 32K fill takes **7 min 55 s vs 2 min 18 s** (68.0 vs 234 tok/s). Decode at 32K is the closest: **28.1 tok/s (Compact, `--cpu-experts 7`) vs 33.05**.
- **Compact vs Ultra:** same decode speed (15.2 either way, the engine is bound by expert traffic, not file size), Ultra prefills ~8% faster. Quality is where they differ: **Ultra tracks the near-lossless reference closely, Compact does not** (below). Ultra needs 42 GiB of pinned RAM, Compact 30 GiB.
- **Drafter on vs off:** no gain on this card. By default the engine **leaves speculative decoding off** (under 40% of experts in VRAM) and its own table says the MTP drafter runs at x0.88 on a 1080 Ti, so the 1.0 GiB drafter file only takes VRAM from experts and costs **-10% (Compact) / -14% (Ultra)**. Forcing `--spec 1` drafts only from n-gram history, not from the MTP head (log: `pred 0/0`, `lookup N/N`), and gives nothing on novel text (13.73). Greedy output is **token-identical with the drafter on and off** (5/5 prompts, both packs).
- **Driver check:** passes. nvdriver reports driver `580.178.04` (nvidia-smi) and `cuDriverGetVersion` = 13000 (CUDA 13.0), above the CUDA 12 engine's floor of 575.51, same as production Strata on this box. Nothing needed bypassing.
- **Quality sanity (greedy, 5 prompts):** all five answers correct on both packs (Canberra, 155 minutes, the 2,469-token needle `coral-beacon-7184`; 32K needle `amber-falcon-1863` passes on every config). Against the llama.cpp reference tokens from 12-17, **Ultra** matches 20/20, 64/64 and 43/43 exactly on three prompts (55/64 and 14/32 on the other two, near-tie flips); **Compact** diverges within the first 2 to 10 tokens on every prompt (different, still coherent, wording).

## Setup

Nothing in `~/engines/strata` (production Qwen4) was touched. Everything is under `~/engines/strata-0235/` and `~/models/nemochonk-strata-0235/` on the bench.

```
# official artifacts (GitHub release v0.2.35, Hugging Face strata-engine/NemoChonk-Nano-95B-A7B-Preview-Strata)
strata-nemochonk-0.1.85-linux-x86_64-cuda-cuda12.tar.gz     # the CUDA 12 engine (GTX 10 / P40 / V100); extracted to ~/engines/strata-0235/engine
NemoChonk-Nano-95B-A7B-{Compact,Ultra,DMTP5}.strata + tokenizer/   # to ~/models/nemochonk-strata-0235
v0.2.35 source tarball -> ~/engines/strata-0235/src             # read only: its planner and tokenizer code, for flags and token ids
```

| Artifact | sha256 | Checked against |
|---|---|---|
| `strata-nemochonk-0.1.85-linux-x86_64-cuda-cuda12.tar.gz` | `fc5496c5d3c1ef95662781ed0c8c76ed3409c16827b515f4bde2ad7615e14a8d` | GitHub release digest and `SHA256SUMS.txt` ([runs/official/SHA256SUMS.txt](runs/official/SHA256SUMS.txt)) |
| `strata-nemochonk` (engine binary inside) | `a0197fdf3c8668c18acba3ff24250e5acfdbfac2b34b1c91883465a69c5c30fe` | `engine-component.json` manifest ([runs/official/](runs/official/)); build `1503ce9f3b2b+cuda12.9-x86_64`, archs `61;70;75;80;86;89;90;120a`, `min_driver` 575.51 |
| `NemoChonk-Nano-95B-A7B-Compact.strata` (38,153,666,560 B) | `27d479070590101277acbeed0efdc0c525b0ee06bbc5b14d464e208560a60812` | HF `SHA256SUMS.txt` and HF LFS oid |
| `NemoChonk-Nano-95B-A7B-Ultra.strata` (50,699,124,736 B) | `ee07f145f15acf958082bae3028c328d13b88d1acc2140597dc1cffc2c84eb1c` | HF `SHA256SUMS.txt` and HF LFS oid |
| `NemoChonk-Nano-95B-A7B-DMTP5.strata` (1,075,544,064 B) | `af6e03223b72cf7533fee38bd378751f35c94bb081b6051ea75d68ab227aa86a` | HF `SHA256SUMS.txt` and HF LFS oid |

All four hashes were recomputed on the bench with `sha256sum` after download and match ([runs/official/hf-SHA256SUMS.txt](runs/official/hf-SHA256SUMS.txt)). The Vision pack (1.74 GB) was not downloaded. The `.sig` files and the ed25519 manifest signature were **not** verified (no key tooling here); the hashes were.

**Not run:** the Strata app, `strata launch` or `strata update`. I drove the **official engine binary directly over its own `--serve` stdin/stdout line protocol** (`GEN <n> <token ids>`; the layer Strata's Python serve talks to), launched through the same nvdriver namespace launcher production uses:

```
sudo -n env LD_LIBRARY_PATH=~/engines/strata-0235/engine python3 ~/nvdriver/tools/rmapi_namespace_launcher.py \
  --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:02:00.0 --user 1000:1000 -- \
  ~/engines/strata-0235/engine/strata-nemochonk --serve --model <pack> --ctx 32768 --ram-gib <N> [extra flags]
```

Token ids come from Strata's own tokenizer code (`tools/nemochonk_tokenizer.py`, pack `tokenizer.json`), which reproduces the llama.cpp token ids of **9/9** 12-17 tokenization checks exactly ([harness/tokcheck.py](harness/tokcheck.py)). Prompts, the Nauta word list, the 3,000-token Nauta text, the shuffled corpus and the needle fill are the 12-17 ones.

### What the official launcher uses for GTX 10 (flags)

I ran the v0.2.35 planner (`strata_control/nemochonk_fit.launch_plan`, `strata_control/nemochonk_family.pinned_ram_gib`) with our cards and live RAM ([harness/ramarg.py](harness/ramarg.py), output in `runs/all/*.ramarg.json`):

| Cards | Planner output | Result |
|---|---|---|
| 1x 1080 Ti | `--ctx 32768 --ram-gib 30.48` (Compact) / `42.17` (Ultra); mode `single_gpu`, tier `hybrid` | works |
| 2x 1080 Ti (symmetric pair) | `--ctx 32768 --peer-device 1 --ram-gib ...`; note "Symmetric dual-GPU pipeline split" | **engine exits 6**: `peer plan: the two cards cannot hold all experts (experts 30.72 GiB [Compact] / 42.21 GiB [Ultra], room 4.31 GiB on GPU0 + 10.12 GiB on GPU1)` ([runs/logs/peer-*.err](runs/logs/)) |

- **Split / placement:** there is no layer split flag. `--peer-device` makes the second card hold *experts only* and needs every expert to fit in the two cards' VRAM. On 2x 11 GB it never can, so the working official path on this box is one card.
- **Expert placement (engine, automatic):** trunk 4.33 GiB + state + 0.78 GiB KV at 32K + scratch in VRAM, then a pool of hot experts (Compact: 1,468 slots + 128 scratch = 4.43 GiB, **10.2% of the 14,336 experts**; Ultra 1,296 slots, 9.0%), all experts pinned in host RAM (`--ram-gib`), LRU promotion after 3 misses. Pascal class table: `W1R=2`, int8 experts, `tmax 1024`, CUDA graphs for T<=8, **CPU experts and drafting default off**.
- **The app does not pass `--cpu-experts`** (`cpu_threads` is None in `launch_plan`). The flag exists in the engine (`--cpu-experts N`: misses at decode are computed on the CPU in place from RAM). It is the largest single lever on this box (table below).
- Drafter (when switched on): `--dmtp5 <DMTP5 file>`. Default context is 131,072; 12 GB cards get 32,768 to 65,536, so I used 32,768 for every run.

## Method (matches 12-17 where the engine allows)

Per configuration, one fresh engine load, then (timed stages only, nothing else running on the bench):

1. **Nauta decode, empty ctx:** 1 discarded 32-token warm-up, then **5 x 128 tokens** on the Nauta story prompt (the kit does 3; the 12-17 median is the middle of 3). Decode tok/s = generated tokens / engine `tg_ms`. TTFT = wall time from request to first token (15-token prompt).
2. **Depth 3,000:** the Nauta 2,440-token text (2,441 with BOS): one cold prefill (1 token out), then 3 x 64-token decodes on the same prompt.
3. **Greedy parity:** the five 12-17 prompts (6, 27, 30, 36, 2,469 tokens), compared with llama.cpp PR #35028 reference tokens and the hand port's tokens from 12-17.
4. **32K cold needle fill:** `fill.py`'s construction (32,256 tokens, needle at 10.0%, `amber-falcon-1863`), 512 max new tokens, low reasoning.

Temperatures and clocks: nvdriver hwmon every 2 s (fan on via `bench-gpu take`); VRAM from `nvidia-smi` through the namespace launcher.

## Results

### Speed, official engine (medians; spread inside one load = (max-min)/mean)

| Config (1 card) | load s | decode empty ctx tok/s, 5 samples | spread | TTFT s (15-tok prompt) | prefill 2,441 tok/s (TTFT s) | decode after 2,441 tok/s (3 samples) | 32K prefill tok/s (time) | 32K decode tok/s (tokens) | 32K needle |
|---|--:|---|--:|--:|--:|---|--:|--:|---|
| **Compact** | 22.3 | **15.25** (15.46, 15.25, 15.25, 15.26, 15.25) | 1.3% | 0.85 | 67.84 (36.2) | 20.61 (19.57, 20.68, 20.61) | 67.97 (7 min 55 s) | 17.56 (109) | pass |
| Compact + drafter | 21.2 | 13.74 (13.87, 13.74, 13.74, 13.74, 13.74) | 1.0% | 0.92 | 67.94 | 20.08 | 67.51 | 15.12 (109) | pass |
| **Ultra** | 34.6 | **15.20** (15.27, 15.20, 15.19, 15.20, 15.20) | 0.5% | 1.11 | 73.37 (33.4) | 29.79 (27.49, 29.91, 29.79) | 74.02 (7 min 16 s) | 14.03 (102) | pass |
| Ultra + drafter | 28.2 | 13.03 (13.07, 13.03, 13.03, 13.03, 13.02) | 0.4% | 1.24 | 72.24 | 27.62 | 73.63 | 12.09 (102) | pass |
| Compact `--cpu-experts 7` | 23.2 | **28.40** (28.81, 28.40, 28.49, 28.26, 27.84) | 3.4% | 0.83 | 67.82 | 29.62 (28.98, 29.83, 29.62) | 68.00 | **28.11** (109) | pass |
| Ultra `--cpu-experts 7` | 28.9 | **26.96** (28.74, 27.43, 26.84, 26.90, 26.96) | 6.9% | 1.11 | 73.99 | 31.99 (30.39, 31.99, 32.02) | not run | not run | not run |

- Two separate loads of Compact `--cpu-experts 7` (`compact-cpu7`, `compact-cpu7-full`) gave 28.41 and 28.40: that is the only cross-load replicate; the other rows are one load each (the 12-17 runs were 3 interleaved loads per arm).
- Decode after a long prompt is faster than at empty context in both receipts because the expert pool warms to the prompt's routing. The default-engine "decode after 2,441" for Ultra (29.8) is higher than Compact's (20.6); Ultra's pool hit rate is higher in the same requests (59% vs 43% at depth, 65% vs 47% empty-ctx), which is probably the reason, but I did not isolate it.
- TTFT for the 15-token prompt includes one decode step of expert fetches; **the 12-17 receipt did not measure TTFT**, so there is no hand-port number to compare.
- The engine re-prefilled the identical 2,441-token prompt on the 3 decode requests (`reused` 0: a fully identical prompt cannot resume from its own end-of-prompt checkpoint). The decode figures use `tg_ms` only, so they are unaffected; the prefill figure is the first, cold request.

### `--cpu-experts` sweep (Compact, empty ctx, 5 samples each)

| `--cpu-experts` | decode tok/s median | CPU threads busy |
|--:|--:|---|
| (default, off on Pascal) | 15.25 | none |
| 4 | 26.83 | 4 |
| 6 | 28.12 | 6 |
| 7 | 28.41 | 7 (what the 12-17 port used) |
| 8 | 28.45 | 8 of 8 |

### Official default vs hand port, same method (4K Nauta numbers are the 12-17 `-ub 512` rows; 32K is the 12-17 cold fill)

| Metric | Hand port (2 cards) | Official Compact (1 card) | Official Compact `--cpu-experts 7` | Official Ultra | Official Ultra `--cpu-experts 7` |
|---|--:|--:|--:|--:|--:|
| Decode, empty ctx (tok/s) | 41.44 | 15.25 | 28.40 | 15.20 | 26.96 |
| Decode after ~3K prompt (tok/s) | 47.12 | 20.61 | 29.62 | 29.79 | 31.99 |
| Prefill ~2.4K to 3K prompt (tok/s) | 226.3 | 67.84 | 67.82 | 73.37 | 73.99 |
| 32K cold prefill (tok/s) | 234.24 | 67.97 | 68.00 | 74.02 | not run |
| 32K decode (tok/s) | 33.05 | 17.56 | 28.11 | 14.03 | not run |
| 32K needle | pass | pass | pass | pass | not run |

Hand-port prefill was measured at 3,000 prompt tokens in the Nauta kit (2,441 here); both are cold, first-request numbers.

### Quality sanity: greedy, same 5 prompts

"prefix" = exact leading token match; "positionwise" = same token at the same index over the shorter length. References: **llama.cpp PR #35028 on the AtomicChat MXFP4_MOE GGUF** (12-17) and **our 12-17 hand port** on the same GGUF. Note the official packs are *different quantizations* (experts 4.02 bpw Ultra / 2.92 bpw Compact, trunk 8.2 to 8.7 bpw) of the same model, so divergence from a 4.25 bpw-expert GGUF is expected for Compact.

| Prompt (tokens in) | Compact | Ultra (default) | Ultra `--cpu-experts 7` |
|---|---|---|---|
| raw_france (6) | 2/32 vs llama; 5/32 positionwise | 14/32 · 20/32 | 14/32 · 20/32 |
| chat_australia (27) | 3/20 · 7/20; "Canberra" | **20/20** · 20/20 | **20/20** |
| chat_time_math (30) | 2/64 · 2/64; "155" | **64/64** | **64/64** |
| chat_code_bal (36) | 8/64 · 8/64 | 55/64 · 55/64 | 41/64 · 54/64 vs llama, **64/64 vs hand port** |
| dsa_2500_needle (2,469) | 10/43 · 12/43; passphrase correct | **43/43** (hand port: 33/43) | 33/43 · 42/43 vs llama, **43/43 vs hand port** |

- Every answer is correct on every config. Ultra stops where llama.cpp stopped (21 and 44 tokens); Compact stops 5 tokens later on those two prompts (26 and 49).
- Ultra with default settings is the closest to llama.cpp (including 43/43 on the DSA needle where the hand port flipped at token 33); **Ultra with `--cpu-experts 7` reproduces the hand port's tokens exactly** on `chat_code_bal` and `dsa_2500_needle` (plausibly because both use the AVX2 CPU expert path while the default engine computes those experts on the GPU; I did not isolate it). The 12-17 receipt showed those two flips are near-ties (0.01 to 3 point gaps); I did not re-measure the gaps here.
- **MTP drafter on vs off: greedy output token-identical on 5/5 prompts** for both packs, as claimed.
- Not done: teacher-forced top-1 / KL (the official numbers are Ultra 98.25% top-1, KLD 0.0097; Compact 94.58%, KLD 0.0418 against BF16, from the Hugging Face model card, not measured here), or the real tool/agent task sets.
- Texts in [runs/parity-texts.json](runs/parity-texts.json); tokens in `runs/all/*.json`.

### VRAM, temperatures, clocks

| Config | GPU0 VRAM after load (nvidia-smi) | GPU1 VRAM | GPU0 temp max / mean | GPU1 temp max | GPU0 core / mem clock (median, hwmon) | GPU0 power mean |
|---|--:|--:|--:|--:|--:|--:|
| Compact | 10,784 MiB of 11,264 | 0 | 70 / 67 C | 55 C | 1,835 / 5,508 MHz | 204 W |
| Compact + drafter | 11,020 MiB | 0 | 76 / 72 C | 48 C | 1,835 / 5,508 MHz | 204 W |
| Ultra | 10,784 MiB | 0 | 77 / 73 C | 51 C | 1,835 / 5,508 MHz | 204 W |
| Compact `--cpu-experts 7` (full) | 10,814 MiB | 0 | 70 / 67 C | 52 C | 1,822 / 5,508 MHz | 212 W |
| Ultra `--cpu-experts 7` | 10,814 MiB | 0 | 68 / 65 C | 36 C | 1,809 / 5,508 MHz | 199 W |

GPU1 sits idle (0 MiB) in every official run; its temperature is heat-soak. Full table incl. every config: [runs/summary.md](runs/summary.md). Clocks and power are as the nvdriver hwmon reports them.

## Caveats

- **One card vs two.** The official engine cannot use both 1080 Tis here (planner's `--peer-device 1` exits 6); the hand port uses both. That is a large part of the gap, not just kernel quality.
- **Different weights.** The hand port ran the AtomicChat MXFP4_MOE GGUF (Q8_0 trunk, MXFP4 experts, 53.38 GB). The official packs are Strata's own `.strata` quantizations (Compact 38.15 GB, Ultra 50.70 GB). Speed comparisons are engine+pack as shipped, not the same bytes.
- **Engine driven directly**, not through the Strata app/CLI. Flags are what the v0.2.35 planner computes for our cards (checked above). If the app adds its own `--cpu-experts` somewhere I missed, it would match the `--cpu-experts 7` rows.
- **Context 32,768 for every run** (the official default for a 12 GB card); the 12-17 Nauta runs used 4,096. The 0.78 GiB of KV costs roughly 190 expert slots (~1%).
- **Warm-cache method, one load per config.** Spreads above are within one load. 12-17 used 3 interleaved loads per arm. Decode samples after the first are nearly flat here (the default engine's pool does not keep warming), so the one-load median is stable, but cross-load variance is only replicated once (28.41 vs 28.40).
- **The MTP head never ran.** The Pascal class table switches it off (x0.88), and `--spec 1` only enables history lookup. I did not try engine environment knobs to force the MTP head on. History-lookup drafting (`--spec 1`, no drafter file needed) raised decode after a 2,441-token prompt from 20.6 to 30.3 tok/s (Compact) and 29.8 to 38.2 (Ultra + drafter file), but that prompt is synthetic word salad that the 64-token continuation repeats; treat it as an artifact, not a chat speed. These rows are `compact-spec1`, `compact-dmtp5-spec1`, `ultra-dmtp5-spec1` in [runs/summary.md](runs/summary.md).
- **Ultra pinned all 42.17 GiB** (RAM was free), so nothing was read from the SSD; on a box with less free RAM the planner reports tier `nvme` for Ultra and speeds would differ.
- **Parity is 5 greedy prompts**, not a quality benchmark; Compact's early divergence is the quantization, not an error (all answers correct).
- **Background jobs:** the bench had no `llama-perplexity` / `llama-imatrix` / upload process running at the start of any timed window ([runs/all/background-jobs-at-start*.txt](runs/all/) are empty), and the harness (`--pause`) would have `SIGSTOP`ped any that appeared (by PID, resumed in a `finally`/trap); none did. A `llama-perplexity` job (cascade3) *was* running during the unrecorded 2-minute smoke test (its numbers are discarded). The Hugging Face downloads finished before the first timed window.
- **Not filed upstream.** Two findings Niko may want (not posted anywhere): the planner emits `--peer-device 1` for a symmetric pair of 11 GB cards the engine then refuses; and `--cpu-experts 7` nearly doubles decode on a Pascal card with 8 CPU threads while the default leaves CPU experts off.

## Bench downtime (Qwen4 service)

All GPU use went through `bench-gpu take` / `bench-gpu free --resume` ([runs/logs/downtime.log](runs/logs/downtime.log)). Production Qwen4 on :8040 reported `loaded: true` after every window and answered a real completion at the end.

| Window | Take (Pacific) | Qwen4 back | Duration | Purpose |
|---|---|---|---|---|
| smoke | 11:58:55 | 12:01:53 | 2 min 58 s | flag discovery (peer start fails), one cold sample |
| 1 | 12:21:24 | 13:12:02 | 50 min 38 s | Compact, Compact+drafter, Ultra, Ultra+drafter, full stages |
| 2 | 13:13:36 | 13:31:52 | 18 min 16 s | peer starts, `--spec 1` arms, first `--cpu-experts 7` |
| 3 | 13:33:07 | 13:52:30 | 19 min 23 s | `--cpu-experts` full runs and sweep |
| **Total** | | | **~91 min** | |

(The scripted `/completion` health probes in windows 1 and 2 got "missing or wrong API key", which shows the service answering but not a completion; final check: `bench-ask` returned a correct answer from production Qwen4 at 13:53 and the `qwen4-play` card-0 service restarted by itself.) Disk: bench `/` 73% before the downloads, 81% at the end (the three packs, 90 GB, plus the 1.1 GB engine).

## Files

- [harness/strata_bench.py](harness/strata_bench.py): drives `strata-nemochonk --serve` (line protocol), the four stages, hwmon/nvidia-smi sampling, CPU-job pausing. [harness/run_window.sh](harness/run_window.sh), [run_extra.sh](harness/run_extra.sh), [run_extra2.sh](harness/run_extra2.sh): the three windows exactly as run. [harness/ramarg.py](harness/ramarg.py): the official planner's `--ram-gib`. [harness/analyze.py](harness/analyze.py): builds [runs/summary.md](runs/summary.md). [harness/tokcheck.py](harness/tokcheck.py), `nauta_3000.txt`, `ref_llama_20261217.json`, `hand_port_20261217.json`: inputs from 12-17.
- [runs/all/](runs/all/): one JSON per config (every request's timings, tokens, sampler rows, nvidia-smi), `*.ramarg.json` (planner output), `peer-*.exit`. [runs/logs/](runs/logs/): engine logs (the first ~60 lines are the namespace launcher's plan), window logs, downtime log. [runs/official/](runs/official/): release `SHA256SUMS.txt`, HF `SHA256SUMS.txt`, engine manifest and `BUILD.json`.

## Credits

- **Niko (coldniko)** for Strata, the 0.2.35 release, the `strata-nemochonk` engine with official Pascal (CUDA 12) support, and the NemoChonk packs.
- Ruben Torney for PR #10138 (the engine our 12-17 port started from), which remains open.
- Mistral AI and NVIDIA for the model and open weights.
