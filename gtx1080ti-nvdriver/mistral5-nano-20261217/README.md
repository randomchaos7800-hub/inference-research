# Mistral 5 Nano (NemoChonk Nano 95B-A7B Preview) on two GTX 1080 Tis (2026-12-17)

**Question:** Mistral released Mistral 5 Nano Preview today, also called NemoChonk Nano (95.2B total / 6.7B active MoE, pretrained with NVIDIA through the Nemotron Coalition). Does it run on our two 2017 Pascal cards with experts in system RAM, and how fast?

**Answer:** it runs, on an unmerged llama.cpp PR. **22.9 tok/s decode, 259 tok/s prefill** (3000-token prompt), with 9 of its 28 MoE layers' experts on the GPUs and the other 19 in system RAM. All 9 timed loads were `ok`. Run-to-run spread was 1.7% or less. Four short sanity prompts were answered correctly at both low and high reasoning effort, and the coding answer passed 8 of 8 asserts. On this box it is slower than Qwen3-Coder-Next 80B (28-33 tok/s) and much slower than Qwen4-35B-A3B (55-57 on llama.cpp, 84-94 on Strata). It is much faster than DeepSeek V4.1 Flash (9.34).

## Release and licence

- Model: [mistralai/NemoChonk-Nano-95B-A7B-Preview](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview) (Mistral's release on Hugging Face, commit `9cd610c3f4de49ebdaed5ca745acee74757713d6`). Mistral's checkpoint ships in its native format (`params.json`, `consolidated-*.safetensors`, 63.3 GB) with the routed experts in MXFP4.
- Licence: **Mistral 5 Ecosystem Open-Weight License**, a modified MIT licence ([LICENSE.md](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview/blob/9cd610c3f4de49ebdaed5ca745acee74757713d6/LICENSE.md)). The weights are open and can be used, modified and redistributed. Companies that offer "Model as a Service", or that have more than $1B in annual revenue, need a separate commercial licence. Section 3 explicitly allows internal testing and benchmarking. Attribution notice: "2026 - Mistral". This is an open-weight licence but not an OSI open-source licence, because of the commercial carve-out.
- Model by Mistral AI, pretrained jointly with NVIDIA. The GGUF conversion is by AtomicChat and the llama.cpp port by ngxson (credits below).

## What we ran

**Weights.** No GGUF from unsloth, bartowski, ggml-org, lmstudio-community or mradermacher existed at the time of the run. We used [AtomicChat/NemoChonk-Nano-95B-A7B-Preview-GGUF](https://huggingface.co/AtomicChat/NemoChonk-Nano-95B-A7B-Preview-GGUF/tree/33135485d074dfb14ae97e65f0c42b35b320fa89), **MXFP4_MOE** (repo commit `33135485d074dfb14ae97e65f0c42b35b320fa89`, 2 shards, 53.38 GB). We picked it for these reasons:
- It keeps Mistral's MXFP4 routed experts byte-for-byte and quantizes the rest to Q8_0, so it is the "native" ~4-bit file and nothing is requantized. Q4_K_M requantizes the MXFP4 experts and ends up larger, at 59.05 GB.
- It was converted from Mistral's checkpoint at `9cd610c` with ngxson's llama.cpp PR (below), using the same BF16-scale fix that the PR later merged as `83a8998`.
- It publishes SHA-256 sums.

| File | Bytes | SHA-256 (verified on the bench, matches the repo's list) |
|---|---|---|
| `NemoChonk-Nano-95B-A7B-Preview-MXFP4_MOE-00001-of-00002.gguf` | 31,282,506,496 | `49135fb4e723d9f8756642bb64b0b9b3aa467a59a3498468509f462d72ab34ed` |
| `NemoChonk-Nano-95B-A7B-Preview-MXFP4_MOE-00002-of-00002.gguf` | 22,100,037,408 | `d8b7bbf6b827438a287b2e8472941ebcc6c9eecf4861cc7115ca918d96e90bd7` |

We considered two other GGUFs and did not use them:
- [mrfakename's MXFP4_MOE](https://huggingface.co/mrfakename/NemoChonk-Nano-95B-A7B-Preview-GGUF) (53.41 GB) needs a separate fork (`fakerybakery/llama.cpp`, architecture name `mistral5`), not the upstream PR.
- ox-ox's BF16-MXFP4 (58 GB) keeps the trunk in BF16, which Pascal can't compute natively.

**Runtime.** Upstream llama.cpp master does not support the architecture yet (issue [#35027](https://github.com/ggml-org/llama.cpp/issues/35027)). We built [PR #35028](https://github.com/ggml-org/llama.cpp/pull/35028) by ngxson ("model : add Mistral NemoChonk Nano and Flash support"). We used its head at the time, `14e7c7adc73efa66de842a1f89802fa03d6c34a6` (master merged in, 2026-12-17 20:30 UTC). The build is in its own directory (`~/llama.cpp-nemochonk`); the production llama.cpp builds were not touched.
- Build: CUDA 12.9, gcc-14, `sm_61` ([harness/build-bench.sh](harness/build-bench.sh)).
- AtomicChat tested these files at the PR's earlier commit `56489a5`. They loaded and ran unchanged at the head.
- The head adds sparse attention (DSA) past 2048 tokens. Our 3000-token prefill and the decode measured after it ran through that path.
- The PR also has an MTP head, but this GGUF has no MTP tensors, so MTP was not tested. Vision was not tested either.
- PR [#35025](https://github.com/ggml-org/llama.cpp/pull/35025) (eauchs, draft, stacked on #35028) was not tested.

**Strata:** no support. Niko1221/Strata is at v0.2.33 (2026-12-16), with no NemoChonk or Mistral 5 code or issues. The "Strata" HF repo that shows up in a search (`Xylolabs/...-Strata-tt-model`) is a different project for Tenstorrent Blackhole cards.

**Box.** `cha0tikbench`:
- 2x EVGA GTX 1080 Ti 11 GB (PCIe 3.0 x8/x8), i7-9700K, 64 GB DDR4-2933, NVMe.
- openSUSE Tumbleweed, kernel 7.3.6.
- nvdriver `nvidia_rs` (production module, srcversion `56C69D1AD6A2808576C1C60`, not changed for this test) with NVIDIA 580.178.04 userspace.
- CUDA programs start through nvdriver's namespace launcher ([harness/llama-server-ns](harness/llama-server-ns)).

## Fitting it on 22 GB

The model has 40 llama.cpp blocks, and 28 of them carry routed experts (blocks 3-5, 7-10, 12-15, 17-20, 22-25, 27-30, 32-34, 36-37). Each expert layer is 1632 MiB in MXFP4, 44.6 GiB in total. Everything else is 5.1 GiB (token embedding and output layer 816 MiB each, Q8_0). With `-ts 30,10` card 0 holds blocks 0-30 and card 1 holds blocks 31-39 plus the output layer. `-ncmoe N` keeps the experts of blocks 0..N-1 in system RAM. The `-ts` split is by block, so the GPU-resident expert layers (the last ones) had to be split across both cards by hand.

Probes (one load + one 64-token completion each, `-c 4096 -b 2048`, logs in [runs/probes/](runs/probes/)):

| `-ncmoe` | `-ts` | `-ub` | Expert layers on GPU | Result | Card 0 / card 1 free MiB | Decode tok/s (64 tokens) |
|---|---|---|---|---|---|---|
| 72 | 1,1 | 512 | 0 | ok (all experts in RAM) | 8056 / 8276 | 19.06 |
| 51 | 58,14 | 2048 | 0 | ok (`-ncmoe` above 40 is the same as all on CPU; we first counted the 72 sub-layers of Mistral's pattern) | 6390 / 8980 | 18.71 |
| 28 | 32,8 | 2048 | 8 | **OOM**: `cudaMalloc failed` for the 1567 MiB compute buffer on card 0 (9387 MiB of weights there) | - | - |
| 28 | 30,10 | 2048 | 8 | ok | 1730 / 400 | 22.23 |
| 27 | 30,10 | 2048 | 9 | ok | 98 / 400 | 23.15 |

`-ncmoe 26` would need another 1632 MiB on card 0, and card 0 has 98 MiB left. Card 1 already holds 5 expert layers plus the 262k-vocab output layer.

## Method

The measurements use Nauta's kit, [`kit/nauta_kit.py`](https://github.com/nauta-project/nauta/blob/03af6905d0aad6645af820d30580f8f48df24dae/kit/nauta_kit.py) from [nauta-project/nauta](https://github.com/nauta-project/nauta) (commit `03af690`, Apache-2.0, sha256 `3158c4aa…5481`), run unmodified, as in [ub-sweep-20261216/](../ub-sweep-20261216/).
- For each load the kit starts `llama-server`, waits for `/health` and sends a discarded warm-up.
- It then measures decode at empty context (median of 3 x 128 tokens, `ignore_eos`, temperature 0), prefill of a 3000-token filler prompt (no cache), and decode at that depth (median of 2 x 64 tokens).
- [harness/rounds.py](harness/rounds.py) replaces only the kit's arm list: 3 placements x 3 rounds, each round in a different order:

```
round 1: nc28ub512  nc28ub2048 nc27ub2048
round 2: nc27ub2048 nc28ub512  nc28ub2048
round 3: nc28ub2048 nc27ub2048 nc28ub512
```

The flags are the same on every load. Only `-ncmoe` and `-ub` change ([harness/run-all.sh](harness/run-all.sh)):

```
llama-server -m NemoChonk-Nano-95B-A7B-Preview-MXFP4_MOE-00001-of-00002.gguf -c 4096 \
  -ncmoe {28|27} -ub {512|2048} \
  -lm none -ngl 99 -ts 30,10 -b 2048 -fa on -t 7 -np 1 -fit off -lv 4
```

- `-lm none` reads the weights into RAM instead of mmapping them. The CPU-side experts end up in pinned host memory (`CUDA_Host` buffer).
- `-lv 4` prints the per-card memory breakdown when the server exits, which is where the VRAM column comes from.
- The kit closes with "Some loads failed" because its one-line summary expects its own 4-arm layout. All 9 loads were `ok` (see [runs/run-all.log](runs/run-all.log)), and the table comes from [harness/analyze.py](harness/analyze.py) reading `runs/nano/result.json`.
- "Spread" is (max - min) / mean over the 3 rounds.

## Results

Medians over 3 rounds; each round's value is the kit's median of its samples.

| Placement | Loads ok | Decode, empty ctx (tok/s) | Spread | Prefill 3000 (tok/s) | Spread | Decode at 3000 | VRAM used card 0 / card 1 MiB (free) | Host RAM, experts (pinned) |
|---|---|---|---|---|---|---|---|---|
| `-ncmoe 28 -ub 512` (8 expert layers on GPU) | 3/3 | 22.43 (22.36 / 22.59 / 22.43) | 1.0% | 153 | 0.2% | 22.31 | 8706 (2266) / 10023 (952) | 33,456 MiB |
| `-ncmoe 28 -ub 2048` | 3/3 | 22.42 (22.42 / 22.36 / 22.72) | 1.6% | 256 | 0.7% | 22.19 | 9267 (1640) / 10599 (310) | 33,456 MiB |
| **`-ncmoe 27 -ub 2048`** (9 on GPU) | 3/3 | **22.94** (23.30 / 22.94 / 22.90) | 1.7% | **259** | 0.5% | **22.83** | 10899 (8) / 10599 (310) | 31,824 MiB |

Notes on the table:
- Host RAM is llama.cpp's `CUDA_Host` model buffer. While serving with `-ncmoe 28`, `free -m` showed 36,563 MiB used of 64,137 ([runs/quality/free-while-serving.txt](runs/quality/free-while-serving.txt)).
- As in the 12-16 sweep, `-ub 2048` leaves decode unchanged and lifts prefill (+68% over 512 here).
- The 9th expert layer on GPU is worth +2.3% decode, outside the 1.0-1.7% spread.
- Decode at depth 3000, through the sparse-attention path, is within 1% of empty-context decode.

**Against what we already measured on this box** (same cards, other models; each from its own write-up):

| Model | Total / active | Engine | Decode tok/s | Receipt |
|---|---|---|---|---|
| Qwen4-35B-A3B UD-IQ4_NL | 35B / 3B | Strata, 2 cards | 84-94 | [chinook-localmaxxing-20261210/](../chinook-localmaxxing-20261210/), [twocard-27b-speed-20261207/](../twocard-27b-speed-20261207/) |
| Qwen4-35B-A3B UD-IQ4_NL | 35B / 3B | llama.cpp, 2 cards | 55-57 | [twocard-27b-speed-20261207/](../twocard-27b-speed-20261207/) |
| Qwen3-Coder-Next 80B-A3B Q4_K_M | 80B / 3B | llama.cpp, `-ncmoe 30-34` | 28.4-33.4 | [bench-queue-20261215/](../bench-queue-20261215/), [ub-sweep-20261216/](../ub-sweep-20261216/) |
| **Mistral 5 Nano MXFP4_MOE** | **95B / 6.7B** | **llama.cpp PR #35028, `-ncmoe 27`** | **22.9** | this folder |
| DeepSeek V4.1 Flash 1214 pruned | 476B (pruned) | Strata DeepSeek engine | 9.34 | [dspark-mre-20261216/](../dspark-mre-20261216/) |

Nano reads about twice as many active weights per token as the A3B models (6.7B vs 3B), and two thirds of its expert layers sit in system RAM. Being slower than Coder-Next at a similar total size is what you'd expect from that. For scale, the PR reports 25.4 tok/s (28.6 with MTP) on an M3 Max with the whole model in unified memory.

## Sanity check (not a quality benchmark)

[harness/quality.py](harness/quality.py) sent four chat prompts to `llama-server --jinja` with the PR's template (`models/templates/mistralai-NemoChonk.jinja`). Settings: Mistral's recommended sampling (`temperature 1.0`, `top_p 1.0`, `min_p 0.005`), seed 42, `-ncmoe 28 -ub 2048 -c 8192`, run once at `reasoning_effort` low and once at high. The coding answer was extracted and run against 8 fixed asserts in a separate `python -I` process. Full outputs, including the reasoning text, are in [runs/quality/low.json](runs/quality/low.json) and [runs/quality/high.json](runs/quality/high.json).

| Prompt | Low effort answer | High effort answer | Tokens (low / high) |
|---|---|---|---|
| Capital of Australia, one word | Canberra | Canberra | 22 / 66 |
| 14:35 to 17:10, minutes | 155 | 155 | 38 / 89 |
| "The dog is sleeping under the kitchen table." into French | Le chien dort sous la table de la cuisine. | same | 68 / 129 |
| `is_balanced(s)` for `()[]{}` | stack solution, **8/8 asserts pass** | same code, **8/8 pass** | 129 / 264 |

The low-effort coding answer, verbatim:

```python
def is_balanced(s: str) -> bool:
    pairs = {')': '(', ']': '[', '}': '{'}
    stack = []

    for char in s:
        if char in '([{':
            stack.append(char)
        elif char in pairs:
            if not stack or stack.pop() != pairs[char]:
                return False

    return not stack
```

That is four easy prompts. They show that the port, the quant and the template produce sensible output on these cards. They don't measure how good the model is.

## Failures

- **OOM:** `-ncmoe 28 -ts 32,8 -ub 2048`. Card 0 got 9387 MiB of weights, and the 1567 MiB compute buffer failed `cudaMalloc` ([runs/probes/nc28-ts32-8-ub2048.log](runs/probes/nc28-ts32-8-ub2048.log)). Moving two blocks to card 1 (`-ts 30,10`) fixed it.
- **Our mistake, no harm done:** the first two probes used `-ncmoe 72` and `51`, which counted Mistral's 72 sub-layers. llama.cpp groups them into 40 blocks, so both runs kept all experts in RAM. They stay in the table as the all-CPU-experts baseline (19.06 tok/s).
- **Build:** the first configure failed because CUDA 12.9 refuses the default gcc 15, and the first link failed because the CUDA libraries weren't on the rpath-link path. Both were fixed with the same settings the production build uses (gcc-14, `-Wl,-rpath-link`).
- Nothing else failed. No Xid or driver errors in `dmesg`, and no card wedged.

## Context length (added 12-17 evening)

Mistral's native limit is **1,048,576 tokens** (`max_position_embeddings`; no RoPE, no YaRN). The model has 8 MQA attention layers with sparse attention, plus 32 linear-attention layers, so its f16 KV cache is only 10 KiB per token (10 GiB at 1M). **All 1M tokens allocate on these two cards** (f16 KV, all experts in RAM, `-ub 512`, 19.1 tok/s empty-context decode). Real fills with a needle went to 256K: the needle was found at 8K, 32K, 128K and 256K. At 256K the fill took 38 minutes (113.8 tok/s average) and decode after it was 13.3 tok/s. A full 1M fill projects to about 7.3 hours, so it was not run. The ladder, fills, OOMs and projection are in [../mistral5-nano-context-20261217/](../mistral5-nano-context-20261217/).

## Bench window

`bench-gpu take` at 13:09:48 and `bench-gpu free --resume` at 13:26:36 (Pacific). Strata's Qwen4 service was down about 17 minutes. It came back with `/health` ok and `loaded: true`. The download (40 MB/s peak, about 29 minutes, through the bench) and the build happened before the window, while Qwen4 kept serving. Disk use went from 70% to 75%.

## Files

- [harness/](harness/): `download.sh` (pinned-commit download + `sha256sum -c`), `build-bench.sh`, `llama-server-ns`, `probe.sh`, `rounds.py`, `run-all.sh`, `analyze.py`, `quality.py`.
- [runs/](runs/): `SHA256SUMS.upstream` (AtomicChat's list), `download.log`, `llama-cpp-commit.txt`, `run-all.log`, `nano/result.json` and every server log (`nano/result_logs/`), the probe logs, and the quality outputs with their server log.

## Credits

- Mistral AI and NVIDIA for the model and the open weights.
- ngxson for the llama.cpp port (PR #35028).
- AtomicChat for the GGUF conversion and its published checksums.
- Nauta ([@i_wanna_trip](https://x.com/i_wanna_trip)) for the measurement kit.
