# Mistral 5 Nano: how much context fits on two 1080 Tis? (2026-12-17)

Follow-up to [mistral5-nano-20261217/](../mistral5-nano-20261217/), same box, same weights (AtomicChat MXFP4_MOE), same llama.cpp build (PR #35028 head `14e7c7a`).

**Question:** can we get a million tokens of context on this model, on two 11 GB Pascal cards with 64 GB of system RAM?

**Answer:** **yes, it allocates the full native 1,048,576-token context**, even with an f16 KV cache. To make room, all 28 expert layers go to system RAM (`-ncmoe 40`) and the micro-batch drops to 512. Decode at empty context is 19.1 tok/s there, against 22.9 in the 4k best config. With a q4_0 cache, 4 expert layers stay on GPU and decode is 19.8.

We did not fill it to 1M. We filled real text with a needle up to **256K (261,632 tokens)**, and the needle was found at every depth (8K, 32K, 128K, 256K). At 256K the fill took 38 minutes (113.8 tok/s averaged over the whole prompt) and decode after it was 13.3 tok/s. Prefill slows as the context grows. Extrapolated, a real 1M fill on the only config that has room for it would take **about 7.3 hours**. Dino capped the fills at 256K partway through the run, and the projection says a 1M fill isn't practical on this box anyway.

## The model's real limit

From Mistral's `params.json` at commit `9cd610c` ([runs/params.json](runs/params.json)), the GGUF metadata, and the model card:

- **Native context: 1,048,576 tokens.** `max_position_embeddings = 1048576`, `yarn = None`, and the GGUF says `nemochonk.context_length = 1048576` (`n_ctx_train` in llama.cpp). The model card lists "Context window: 1M tokens" and its vLLM example uses `--max-model-len 1048576`. So 1M is in spec. No rope or YaRN extension is involved, and nothing here goes beyond spec.
- **No positional encoding in attention.** `nope = "nope"`, the indexer has `rope_head_dim = 0`, and llama.cpp reports `rope type = -1`, `n_rot_k = 0`. `rope_theta` is present but unused. Position comes from the linear-attention layers.
- **Hybrid layout.** Mistral's 72 sublayers (`hybrid_layer_pattern`) are 32 `M` (gated delta-rule linear attention, "GDP", 24 QK heads x 128 and 24 V heads x 64, a fixed-size recurrent state), **8 `*` full attention layers**, 28 `E` MoE layers and 4 `-` dense MLPs. llama.cpp groups them into 40 blocks; the attention layers are blocks 3, 7, 12, 17, 22, 27, 32 and 36.
- **Attention layers:** 16 query heads, **1 KV head** (MQA), head dim 256 for K and V. They use DeepSeek-style sparse attention (DSA): a 4-head, 128-dim "lightning indexer" scores every earlier token and each query attends only to the top 2048. Mistral runs the KV cache and the indexer in FP8; llama.cpp stores both at whatever `-ctk/-ctv` says.
- **KV cache per token** (8 attention layers; K and V are 256 each; the indexer keeps one 128-dim key per layer):

| Cache type | Main K+V per token | Indexer K per token | Total per token | At 1,048,576 tokens |
|---|---|---|---|---|
| f16 | 8 x 2 x 256 x 2 B = 8,192 B | 8 x 128 x 2 B = 2,048 B | 10,240 B | **10.0 GiB** |
| q8_0 | 4,352 B | 1,088 B | 5,440 B | 5.3 GiB |
| q4_0 | 2,304 B | 576 B | 2,880 B | 2.8 GiB |

These match what llama.cpp allocated (`llama_kv_cache: size = 8192 MiB` plus `2048 MiB` for the indexer at 1M f16, and so on; see the ladder logs). The 32 linear-attention layers add a fixed 54 MiB of recurrent state no matter how long the context is. That, plus MQA's single KV head, is why 1M of KV is only 10 GiB at f16. If all 40 blocks had this attention it would be 50 GiB.

**The real wall is the compute buffer, not the KV cache.** The indexer scores every cached token for every token in the micro-batch, and llama.cpp reserves that score buffer for the full context. Measured per card, it is about 6 bytes x context x `-ub`:

| Context | `-ub` | Compute buffer, card 0 / card 1 (MiB) |
|---|---|---|
| 4,096 | 2048 | 1,567 / 769 (12-17 base run) |
| 131,072 | 2048 | 2,081 / 1,752 |
| 262,144 | 2048 | 3,264 / 3,288 |
| 524,288 | 512 | 1,584 / 1,590 |
| 1,048,576 | 512 | 3,120 / 3,126 |
| 1,048,576 | 1024 | 6,228 / 6,228 |

At 1M, `-ub 2048` would need about 12.4 GiB per card, more than an 11 GB card has. So at 1M the micro-batch has to drop to 1024 or 512, and prefill pays for that (each micro-batch drags the RAM-side experts over PCIe, so fewer tokens per batch means more trips).

## Allocation ladder

Each row is one load of `llama-server` at that `-c`, followed by one 64-token completion at empty context. Then the server is stopped ([harness/ctxprobe.sh](harness/ctxprobe.sh)). The flags are the same as the 12-17 run, plus `-ctk/-ctv` and `--cache-ram 0`: `-lm none -ngl 99 -b 2048 -fa on -t 7 -np 1 -fit off -lv 4`. "Free" is what llama.cpp's exit breakdown reports per card. "Min RAM avail" is the lowest `available` from `free -m`, sampled every second during the load. The box has no swap configured (`Swap: 0`), so the watch was on available RAM, and the script would have killed any load that dropped below 3 GB. Logs for every row are in [runs/ladder/](runs/ladder/), and the summary lines are in [runs/ladder.tsv](runs/ladder.tsv).

| Context | KV | `-ncmoe` | `-ts` | `-ub` | Result | Card 0 free / card 1 free (MiB) | Min RAM avail (MiB) | RAM used serving (MiB) | Decode, empty ctx (tok/s) |
|---|---|---|---|---|---|---|---|---|---|
| 32,768 | f16 | 27 | 30,10 | 2048 | **OOM** card 0: `allocating 1697.53 MiB on device 0: cudaMalloc failed` (compute buffer) | - | 30,338 | - | - |
| 32,768 | q8_0 | 27 | 30,10 | 2048 | **OOM** card 0: `allocating 1687.56 MiB` (a smaller KV doesn't help; the compute buffer grew) | - | 30,311 | - | - |
| 32,768 | f16 | 28 | 30,10 | 2048 | ok | 1,390 / 218 | 28,271 | 35,866 | 22.52 |
| 131,072 | f16 | 28 | 30,10 | 2048 | **OOM** card 1: `allocating 1752.03 MiB on device 1` | - | 28,708 | - | - |
| 131,072 | f16 | 29 | 32,8 | 2048 | **OOM** at warm-up, card 0: `CUDA error: out of memory` in `cudaFuncGetAttributes` (buffers fit, no headroom left) | - | 26,587 | - | - |
| 131,072 | q4_0 | 29 | 32,8 | 2048 | ok | 806 / 1,186 | 26,178 | 37,958 | 21.79 |
| 131,072 | f16 | 31 | 32,8 | 2048 | ok | 3,260 / 1,074 | 22,902 | 41,235 | 21.01 |
| 131,072 | f16 | 33 | 30,10 | 2048 | ok | 5,182 / 738 | 21,263 | 42,874 | 20.46 |
| 262,144 | f16 | 40 | 20,20 | 2048 | ok | 4,542 / 3,904 | 14,111 | 50,025 | 19.07 |
| **262,144** | **f16** | **36** | **20,20** | **2048** | ok (**used for the fills**) | 4,542 / 640 | 17,418 | 46,719 | 19.98 |
| 524,288 | f16 | 40 | 20,20 | 512 | ok | 4,942 / 4,322 | 14,691 | 49,445 | 19.18 |
| 524,288 | q8_0 | 40 | 20,20 | 2048 | ok | 1,410 / 796 | 13,009 | 51,127 | 18.70 |
| **1,048,576** | **f16** | **40** | **20,20** | **512** | **ok** | 846 / 226 | 14,096 | 50,040 | **19.10** |
| 1,048,576 | f16 | 40 | 20,20 | 1024 | **OOM** card 0: `allocating 6240.02 MiB` | - | 15,451 | - | - |
| 1,048,576 | q8_0 | 37 | 20,20 | 512 | ok | 3,248 / 1,002 | 15,760 | 48,376 | 19.25 |
| 1,048,576 | q8_0 | 40 | 21,19 | 1024 | **OOM** card 1: `allocating 6231.02 MiB` | - | 15,453 | - | - |
| 1,048,576 | q4_0 | 36 | 20,20 | 512 | ok | 4,528 / 650 | 17,438 | 46,699 | **19.78** |
| 1,048,576 | q4_0 | 40 | 20,20 | 1024 | ok (used for the 1M-config fills) | 1,414 / 800 | 13,026 | 51,111 | 18.78 |
| 1,048,576 | q4_0 | 40 | 20,20 | 2048 | **OOM** card 0: `allocating 12456.07 MiB` | - | 15,473 | - | - |
| 1,048,576 | f16, **`-nkvo`** (KV in host RAM) | 40 | 20,20 | 512 | ok, but see below | 4,724 / 3,850 | **3,808** | 60,320 | 12.43 |

Notes on the ladder:
- The `-ncmoe` values are the ones that worked, not a proven minimum at every size. Where card 0 shows several GB free (for example 262,144 f16 at `-ncmoe 36`), another expert layer could probably fit with an `-ot` placement. `-ncmoe` plus a block split can only take experts off in order from block 0. At `-ts 20,20` every GPU-resident expert layer sits on card 1.
- `-ts 20,20` puts 4 of the 8 attention layers on each card (blocks 3/7/12/17 and 22/27/32/36), so the KV splits evenly.
- **`-nkvo` is not worth it here.** It moves the 10 GiB KV cache to host RAM, but the compute buffers got larger on the GPUs (4.4 / 4.6 GiB vs 3.1), host RAM fell to **3.8 GB available** (60.3 GB used of 64), and empty-context decode dropped from 19.1 to 12.4 tok/s because attention now runs on the CPU against the cache in host RAM. With no swap on this box, that is one browser tab away from the OOM killer, so we didn't fill it.
- The decode column is one 64-token sample at empty context. It is a sanity number, not a Nauta-kit median like the 12-17 table.

**Max allocated context: 1,048,576 tokens** (the model's native maximum) with f16, q8_0 and q4_0 KV caches. We did not try above 1M. That would be beyond spec, and since the model uses no RoPE there is no rope or YaRN setting to stretch.

## Real fills and needle check

[harness/fill.py](harness/fill.py) builds each prompt from real text and sends it as one `/completion` with `cache_prompt: false`, so the whole prompt is prefilled every time. Each prompt has these parts:
- The chat template prefix at `reasoning_effort: low`.
- A haystack of real documents: llama.cpp's markdown docs plus plain-text files from the bench's `/usr/share/doc`, deduplicated, shuffled with seed 0 and cut to 6,000,000 characters, which is 1,786,706 tokens. [harness/build_corpus.py](harness/build_corpus.py) builds it; the corpus sha256 is `e7f2cac2ab2b1f2cdb77390b5592ce785e228b65ad57d079289223147bcdd8d2`. The corpus itself isn't committed because it is other projects' docs.
- A needle at 10% of the prompt: "Note for the reader: the secret passphrase for the lighthouse archive is `<code>`. Remember it." Each depth has a different code.
- At the end: "Question: what is the secret passphrase for the lighthouse archive, mentioned somewhere in the documents above? Reply with the passphrase only."

Sampling was temperature 0, up to 512 new tokens, stopping at EOS. **Pass** means the code appears in the final answer, after the model's `[/THINK]` token. A mention only in the reasoning doesn't count. Prefill tok/s is llama-server's `prompt_per_second` for the whole prompt, so it is the average from 0 to that depth. Decode tok/s is `predicted_per_second` for the reasoning plus the answer, measured right after the fill. Each depth was run once.

**Fill config A** (the fastest config that holds 256K): `-c 262144 -ncmoe 36 -ts 20,20 -ub 2048`, f16 KV ([runs/fills/f16-ub2048-256k.jsonl](runs/fills/f16-ub2048-256k.jsonl), server log next to it).

| Depth (prompt tokens) | Needle at token | Prefill tok/s (avg over fill) | Fill time | Decode tok/s after fill (tokens) | Needle |
|---|---|---|---|---|---|
| 7,680 | 782 | 205.6 | 37 s | 19.36 (48) | **pass** (`violet-harbor-4729`) |
| 32,256 | 3,239 | 194.7 | 2 min 46 s | 18.71 (118) | **pass** (`amber-falcon-1863`) |
| 130,560 | 13,070 | 152.4 | 14 min 17 s | 15.76 (102) | **pass** (`copper-meadow-5302`) |
| **261,632** | 26,177 | **113.8** | **38 min 19 s** | **13.28** (80) | **pass** (`silver-canyon-9146`) |

The model's reasoning at 256K, verbatim: *"I need to respond with the passphrase only. Should locate in docs. I saw in pip changelog 21.2.2: "Note for the reader: the secret passphrase for the lighthouse archive is silver-canyon-9146. Remember it." I'll output exact silver-canyon-9146. Ensure no extra."* The answer was `silver-canyon-9146`. The needle did land in a pip changelog.

**Fill config B** (the 1M allocation, for the projection): `-c 1048576 -ncmoe 40 -ts 20,20 -ub 1024`, q4_0 KV ([runs/fills/q4-ub1024-1m.jsonl](runs/fills/q4-ub1024-1m.jsonl)). These two fills ran on an earlier version of `fill.py`: `ignore_eos` set, 160 new tokens, no `[/THINK]` split. We changed it because with `ignore_eos` the model keeps talking after its answer. The records hold the full text, and both final answers were the right code before the run-on.

| Depth | Prefill tok/s | Fill time | Decode tok/s (160 tokens) | Needle |
|---|---|---|---|---|
| 8,032 | 130.0 | 1 min 2 s | 17.90 | pass, final answer `violet-harbor-4729` |
| 32,608 | 122.9 | 4 min 25 s | 15.71 | pass, final answer `amber-falcon-1863` |

Config B prefills at about 63% of config A's rate. All 28 expert layers sit in RAM, and the micro-batch is half the size, so the experts make twice as many trips over PCIe per token.

**Needle summary: 6/6 pass** (4 depths on config A, 2 on config B). That is one needle, at 10% depth, per fill. It shows the long-range retrieval path (DSA indexer + top-2048 attention) finds a planted fact 235K tokens back. It is not a RULER-style long-context benchmark. Mistral's model card publishes no long-context evals.

## Projecting a 1M fill

Prefill gets slower as the context fills, because the indexer scores every earlier token. On config A the fill times fit `T(N) = a*N + b*N^2/2` closely: a = 4.40 ms/token, b = 3.35e-8 s per token per token of depth, within 7% of all four measured points (under 1% at 128K and 256K). That puts the instantaneous prefill rate at about 227 tok/s near empty, 114 at 128K and 76 at 256K.

A 1M context only fits in config B (or slower). Using config B's measured base rate (a = 7.57 ms/token from its 8K/32K fills) with config A's slowdown term:

- **1,048,576 tokens ≈ 7.3 hours** (26,400 s, about 40 tok/s averaged; the last tokens go in at about 23 tok/s).
- 524,288 tokens ≈ 2.4 hours on config B.
- Even with no slowdown at all, 1M at config B's 130 tok/s is 2.2 hours.

This is a 4x extrapolation beyond the deepest measured point (256K), so treat it as an estimate. The fit is a smooth model, not a measured fill. By the same linear trend, decode after a 1M fill would be about 6-7 tok/s, against 13.3 after 256K. That is also extrapolated.

## Failures

- **OOMs** (exact messages in the ladder table and logs). Every one was a compute-buffer `cudaMalloc`, never the KV cache. 32K at the 4k-best placement (`-ncmoe 27`) fails even with q8_0 KV. 128K fails at `-ncmoe 28` and at `-ncmoe 29 -ts 32,8` with f16 (the latter at warm-up). At 1M, f16 `-ub 1024`, q8_0 `-ub 1024` and q4_0 `-ub 2048` all fail.
- **`-nkvo`** loaded at 1M but left 3.8 GB of RAM available and decoded 35% slower. Not pursued.
- **Not run:** a 1M fill (projected 7.3 h; out of scope after Dino capped fills at 256K), and fills at 512K. We did not use RoPE or YaRN extension. None was needed, since 1M is native.
- **Harness change mid-run:** config B's two fills used the `ignore_eos` version of `fill.py`, as described above.
- No card wedged. `dmesg` shows no Xid or fault lines during the window. The lowest available RAM was 3.8 GB (the `-nkvo` probe) and otherwise 13.0 GB. The highest used was 60.3 GB. Disk stayed at 75%.

## Bench window

`bench-gpu take` at 15:04:11 and `bench-gpu free --resume` at 16:20:53 (Pacific). Strata's Qwen4 answered `/health` with `loaded: true` at 16:21:12. **Qwen4 was down 77 minutes.** The RAM/disk sampler log for the whole window is [runs/ram-sampler.log](runs/ram-sampler.log) (time, MiB used, MiB available, disk %).

## Files

- [harness/](harness/): `ctxprobe.sh` (one ladder load), `serve.sh` / `stop.sh` (server for fills), `fill.py` (haystack + needle + timings), `build_corpus.py`, `llama-server-ns` (nvdriver namespace launcher, same as 12-17).
- [runs/](runs/): `params.json` (Mistral's, commit `9cd610c`), `ladder.tsv` + `ladder/*.log` (every load), `fills/` (JSONL records with the full model output, and both server logs), `ram-sampler.log`.

## Credits

Same as [the 12-17 run](../mistral5-nano-20261217/#credits): Mistral AI and NVIDIA for the model, ngxson for the llama.cpp port (PR #35028), and AtomicChat for the GGUF.
