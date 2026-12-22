# Nemotron 3.5 Lightning PF-Q4_1 on 2x GTX 1080 Ti (2026-12-21)

Tom Burnsed's upload, [Beer-Gut-Boomer/Nemotron-3.5-Lightning-30B-A3B-Pascal-sm61-GGUF](https://huggingface.co/Beer-Gut-Boomer/Nemotron-3.5-Lightning-30B-A3B-Pascal-sm61-GGUF). Standard GGUF v3, architecture `nemotron_h_moe`, context length 1,048,576. Not an sFNX engine file. `pf-engine` is not installed on this box. The run is llama.cpp, which the card lists as a supported engine.

Box: cha0tikbench, 2x EVGA GTX 1080 Ti 11 GB (GP102, sm_61, 11,264 MiB), i7-9700K, 62 GB RAM. Driver reported by nvidia-smi: 580.178.04. CUDA through the nvdriver rmapi namespace launcher. llama.cpp commit `eb5ae10` (`~/llama.cpp-muse/build-cuda`, build string `b1-eb5ae10`).

## Short answer

**The card's row split does not load. Layer split does. Prefill at 4,096 tokens is 2,341.8 tok/s median. Decode of 256 tokens is 112.8 tok/s median. Both cards stayed inside 11 GB. Three short prompts were coherent and factually right. No Xid.**

The exact failure on the card's dual-1080-Ti line (`-sm row`):

```
llama_model_load: error loading model: device CUDA0 does not support split buffers
```

Same file, same `-ngl 99`, equal split, `-sm layer` instead of `-sm row`, loaded and ran.

## What was downloaded

Only `nemotron-3.5-lightning-30b-a3b-PF-Q4_1.gguf`. Nothing on the drive was deleted.

| File | Bytes | GiB | Ran? |
|---|---:|---:|---|
| PF-Q4_1.gguf | 20,918,093,312 | 19.48 | yes |
| PF-Q8_0.gguf | 33,585,502,912 | 31.28 | no, does not fit 22 GB |

SHA256 of the Q4_1 file, checked on the bench against `SHA256SUMS.txt`: `3683fc094a8ceae27682eaeb2cb86545010f944ad5699dc5a9b154de090e7f8e` OK. That matches the Hugging Face LFS oid. The model card table says this file is 31.15 GiB and gives sha prefix `64e17566`. Both of those are wrong. The Q8_0 row (31.28 GiB, prefix `9253ade4`) matches the LFS size.

Audit JSON: 417 tensors, 171 Q4_1, 244 F32, 2 Q8_0, `bad_count` 0. llama.cpp describes the load as `nemotron_h_moe 31B.A3.5B Q4_1`, 32,913,266,240 parameters, 20,910,195,968 bytes of tensors.

Drive before the download: 129 GB free (87%). After: 109 GB free (89%). The imatrix (110 MB) was not downloaded. It is not needed to run the GGUF.

## How it was run

GPU window: `bench-gpu take grok tom-nemotron` at 17:51:25-08:00. Both cards were idle (0 MiB used) before the load. A 60 minute watchdog was armed at 17:51:26. It did not fire. The orphaned `sleep` was killed after restore.

llama-bench treats a comma in `-ts` as two separate runs, so the equal split is written `-ts 1/1` there. That is the same 1,1 split the card writes for llama-cli.

Row attempt (failed in under a second):

```
llama-bench -m nemotron-3.5-lightning-30b-a3b-PF-Q4_1.gguf -ngl 99 -sm row -ts 1/1 -p 4096 -n 256 -r 3
```

Layer run (the numbers below):

```
llama-bench -m nemotron-3.5-lightning-30b-a3b-PF-Q4_1.gguf -ngl 99 -sm layer -ts 1/1 -p 4096 -n 256 -r 3
```

Defaults left in place: batch 2048, ubatch 512, 8 threads, KV f16, flash attention field `-1` (auto). llama-bench warmup ran before the three measured reps. Prefill and decode are separate tests. Decode is 256 tokens at depth 0 (empty prompt), not decode after the 4K fill. Context for the prefill test is 4,096. The GGUF's 1,048,576 context was not allocated.

Quality prompts used llama-cli, same offload, because row split cannot load:

```
llama-cli -m ...PF-Q4_1.gguf -ngl 99 -sm layer -ts 1,1 -c 4096 -n 768 --temp 0.6 --single-turn
```

`-c 4096` is required. llama-cli's default context is 0, which means the model's 1,048,576.

Script and raw logs: [run.sh](run.sh), [run.log](run.log), [bench-row.err](bench-row.err), [bench-layer.jsonl](bench-layer.jsonl), [bench-layer.err](bench-layer.err), [smi.csv](smi.csv), [numbers.txt](numbers.txt).

## Numbers

llama-bench, layer split, three reps after warmup. Median is the middle sample.

| Test | Samples (tok/s) | Median |
|---|---|---:|
| pp4096, n_gen 0, depth 0 | 2402.25, 2341.81, 2340.62 | 2341.81 |
| tg256, n_prompt 0, depth 0 | 112.676, 112.853, 112.786 | 112.786 |

The first prefill rep is 2.6% above the other two. The median sits on the lower pair. Decode stdev is 0.09 tok/s.

nvidia-smi through the namespace launcher, every 15 s. Memory clock was 5508 MHz on both cards the whole window.

| Time | Card | Temp C | Util | VRAM MiB | Graphics MHz | Power W |
|---|---:|---:|---:|---:|---:|---:|
| 17:51:26 idle | 0 | 65 | 0% | 0 | 1936 | 128 |
| 17:51:26 idle | 1 | 58 | 0% | 0 | 1987 | 127 |
| 17:51:41 bench | 0 | 65 | 74% | 9218 | 1809 | 97 |
| 17:51:41 bench | 1 | 58 | 99% | 10454 | 1771 | 230 |
| 17:51:56 quality | 0 | 64 | 6% | 9202 | 1936 | 179 |
| 17:51:56 quality | 1 | 61 | 82% | 10272 | 1936 | 195 |
| 17:52:12 quality | 0 | 64 | 50% | 9202 | 1936 | 186 |
| 17:52:12 quality | 1 | 62 | 50% | 10272 | 1987 | 210 |

Peak VRAM in those samples: 9,218 MiB on card 0 and 10,454 MiB on card 1, out of 11,264. Card 1 had about 810 MiB free. Peak power 186 W / 230 W. Peak temp in the samples: 65 C / 62 C. Card 0 was already 65 C when the previous model had just stopped, and it did not rise. Card 1 went from 58 C to 62 C.

`dmesg` from the start of the window through restore, filtered for Xid, MMU, oops, bug, and fault, excluding the launcher's planned lines: [dmesg-hits.txt](dmesg-hits.txt) is empty.

## Quality

Three prompts, temp 0.6, cap 768 tokens. llama-cli's own timing line is generation around 110 tok/s, in line with the bench. Full text is in the quality files.

| Prompt | Result |
|---|---|
| Bat and ball, $1.10 total, bat costs $1.00 more | Coherent. Sets up `2x + 1.00 = 1.10` and answers 5 cents. The check (bat $1.05, ball $0.05) is right. |
| Python `fib`, nth Fibonacci, a loop, under 15 lines | Coherent. Five-line loop, `F(0)=0`, `F(1)=1`, returns `a`. Correct. |
| Capital of Australia, one sentence | Coherent. "Canberra is the capital city of Australia." |

The think blocks narrate the steps ("Here's a thinking process") and then the answer is clean. No collapse, no repetition, no refusal.

## Production

| | Time (bench, -08:00) |
|---|---|
| Take | 17:51:25 |
| 8040 `loaded: true` | 17:52:24 |
| 8041 `{"status":"ok"}` | 17:54:04 (unit started 17:52:42, listening 17:54:04) |
| Restore finished | 17:54:05 |

8040 was down about 59 seconds. 8041 was down about 2 minutes 40 seconds. After restore, owner was `serving qwen4 on strata (card 1, port 8040)`, `llama-qwen4.service` active, `qwen4-play` active. A later nvidia-smi showed both cards loaded again (10,498 MiB and 10,566 MiB).

## What failed

1. **`-sm row` does not load** on this llama.cpp build under nvdriver. Error text above. No second row attempt. The numbers are layer split.
2. **Q8_0 was not run.** 31.28 GiB does not fit in 22 GB.
3. **The model card's Q4_1 size and sha prefix do not match the file.** SHA256SUMS does.
4. Nothing else failed. No OOM, no Xid, no hang. The watchdog did not have to free the cards.
