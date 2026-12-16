# Bench queue at 48 GB RAM: Qwen3-Coder-Next 80B on llama.cpp, Chinook's two-card OOM fix -- 2026-12-15

**Question:** three things queued for the last day before the RAM upgrade: (1) does `-Xptxas -dlcm=ca` help Strata's DeepSeek engine (reported in [../deepseek-v41-flash-20261214/](../deepseek-v41-flash-20261214/#12-15-midday-__ldg-vs-__ldg---dlcmca-controlled-coldwarm-48-gb)), (2) how fast does Qwen3-Coder-Next 80B-A3B run on two 1080 Tis with its experts partly in system RAM, and (3) does Chinook's prompt-chunk change fix the two-card out-of-memory we hit on 12-08?

**Answer (short):**
- **Qwen3-Coder-Next 80B-A3B Q4_K_M (48.7 GB file): 33.4 tok/s decode, 169 tok/s prompt** with llama.cpp aa16847, `--no-mmap`, 30 layers' experts on the CPU, layers split 39/9 between the cards. With mmap the file does not fit in the 46 GB page cache and the same split drops to 23.7 tok/s with a 6-minute load. 3 of 3 code-quality prompts correct. (After the RAM went to 64 GB this became 32.1 with `--no-mmap`, and mmap became usable: [../ram-64gb-20261215/](../ram-64gb-20261215/).)
- **llama.cpp from 12-15 (17cc846) needs `GGML_CUDA_DISABLE_FUSION=1` on Pascal** and was 13% slower on decode than the 12-07 build at the same settings.
- **Chinook: the 12-08 OOM is gone.** v0.14.0 plus PR #48 loads Qwen4-35B-A3B UD-IQ4_NL on two cards by falling back to cached tensor parallel; 24/24 requests OK. The new `--fnfl-prompt-chunk` frees 0.49 / 0.74 GiB per card as advertised, but the expert cache takes that memory, so peak VRAM does not drop, and smaller chunks cost 12-18% prefill on mid-length prompts.
- No wedge, no Xid, no reboot. Chinook max 72 C.

## Box and setup
Two GTX 1080 Ti (nvdriver production build, NVIDIA 580.178.04 userspace, CUDA 12.9), i7-9700K (8 cores), 46 GB usable RAM, Kingston NV3 NVMe. GPU windows 11:26-12:29; production Qwen4 resumed after each. The bench's own write-up, unedited apart from the address: [RESULTS-bench.md](RESULTS-bench.md).

## Qwen3-Coder-Next 80B-A3B Q4_K_M ([qwen3-coder-next/](qwen3-coder-next/))
Model: `Qwen_Qwen3-Coder-Next-Q4_K_M.gguf` (48.7 GB, sha256 `78f38fe85daaab51…` as recorded on the bench; llama.cpp reports 45.38 GiB, 79.67 B parameters). 48 layers, about 1.03 GB of experts per layer. `-ncmoe N` keeps the experts of layers 0..N-1 on the CPU, so `-ts` has to give the card that holds layers N and up no more than about 9 of them.

Command: `llama-bench -m <gguf> -ngl 99 -ncmoe N -ts A/B -fa on -t 7 -p 512 -n 64 -r 2 [-lm none]` ([run.sh](qwen3-coder-next/run.sh), [run-nommap2.sh](qwen3-coder-next/run-nommap2.sh)).

| Build | Load | -ncmoe | -ts | pp512 tok/s | tg64 tok/s | raw |
|---|---|---:|---|---:|---:|---|
| aa16847 (12-07) | mmap | 36 | 1/1 | OOM on card 1 | | [bench-new-36.log](qwen3-coder-next/logs/bench-new-36.log) |
| aa16847 | mmap | 38 | 1/1 | 97 ± 12 | 27.7 | [bench-new-38-1x1.log](qwen3-coder-next/logs/bench-new-38-1x1.log) |
| aa16847 | mmap | 34 | 41/7 | 68 ± 21 | 25.6 | [bench-new-34-41x7.log](qwen3-coder-next/logs/bench-new-34-41x7.log) |
| aa16847 | mmap | 32 | 40/8 | 35 ± 15 | 22.5 | [bench-new-32-40x8.log](qwen3-coder-next/logs/bench-new-32-40x8.log) |
| aa16847 | mmap | 30 | 39/9 | 40 ± 16 | 23.7 | [bench-new-30-39x9.log](qwen3-coder-next/logs/bench-new-30-39x9.log) |
| aa16847 | mmap | 28 | 38/10 | OOM on card 0 | | [bench-new-28-38x10.log](qwen3-coder-next/logs/bench-new-28-38x10.log) |
| 17cc846 (12-15), fusion off | mmap | 38 | 1/1 | 67 ± 20 | 24.1 | [bench-b1215-best.log](qwen3-coder-next/logs/bench-b1215-best.log) (its -ncmoe 32 and 36 tries OOMed on card 1) |
| aa16847 | `-lm none` | 38 | 1/1 | 142 ± 1 | 28.6 | [bench-nommap-38-1x1.log](qwen3-coder-next/logs/bench-nommap-38-1x1.log) |
| aa16847 | `-lm none` | 34 | 41/7 | 154 ± 1 | 31.4 | [bench-nommap-34-41x7.log](qwen3-coder-next/logs/bench-nommap-34-41x7.log) |
| aa16847 | `-lm none` | 32 | 40/8 | 161 ± 1 | 32.2 | [bench-nommap-32-40x8.log](qwen3-coder-next/logs/bench-nommap-32-40x8.log) |
| aa16847 | `-lm none` | **30** | **39/9** | **169 ± 1** | **33.4** | [bench-nommap-30-39x9.log](qwen3-coder-next/logs/bench-nommap-30-39x9.log) |

- With mmap, the 48.7 GB file cannot stay in a 46 GB page cache, so experts page in from the NVMe at about 90-130 MB/s during the run. The more layers on the GPU, the worse it got, which is the opposite of normal. `-lm none` (`--no-mmap` in `llama-server`) reads the CPU-side experts into RAM once; stable (± 1) and fastest.
- **Quality** ([quality-ncmoe38/](qwen3-coder-next/quality-ncmoe38/); `llama-server -ncmoe 38 -ts 1,1 -c 16384 -fa on -t 7 --jinja`, mmap, temperature 0, top_k 1): iterative Fibonacci correct (with a negative-n check); both planted bugs found and fixed; correct heat-pump explanation; on the 386-token speed prompt it noticed the request was repeated eight times. 3 of 3, no loops. Server load with mmap took about 6 minutes.
- The first attempt used the wrong split and was aborted ([run-attempt1.log](qwen3-coder-next/run-attempt1.log)); the first `--no-mmap` attempt used a flag this `llama-bench` does not accept (`-mmp 0`) and was rerun with `-lm none` ([run-nommap-attempt1.log](qwen3-coder-next/run-nommap-attempt1.log)).

## Chinook v0.14.0 + PR #48 on two cards ([chinook-48/](chinook-48/))
- On 12-08, Chinook v0.8.1 failed to load Qwen4-35B-A3B UD-IQ4_NL on two cards: `load: cudaMalloc of 11708559360 bytes on device 0: out of memory`. Chinook's author added a runtime `--fnfl-prompt-chunk` flag as [PR #48](https://github.com/danexpo/chinook/pull/48) (merged), the day after the v0.14.0 tag.
- Build: 682c2ff in its own worktree, sm_61, `-DFNFL_PASCAL=ON`, same cmake line as our 0.9.4 build ([build.sh](chinook-48/build.sh), trimmed [build log](chinook-48/build.trimmed.log)). `fnfl-safety state-blob-test` PASS, `fnfl-prompt-chunk-test` 63 passed / 0 failed.
- Server: `CHINOOK_HOST_RESERVE_MIB=1024 llama-server -m Qwen4-35B-A3B-UD-IQ4_NL-00001-of-00002.gguf -c 32768 -np 1 -t 7 [--fnfl-prompt-chunk N]`, raw `/completion`, temperature 0, seed 1; short, 4.4K and 22K prompts ([run.sh](chinook-48/run.sh), [client.py](chinook-48/client.py)).

| Chunk | Load | Plan estimate GiB/card | Free before pool | Expert slots | Short tg | 4.4K pp / tg | 22K pp / tg | Peak VRAM |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| default 8192 | 24 s, cached TP | 13.05 | 6.865 GiB | 6725 | 40-53 | 865-1062 / 41-46 | 1083 / 48 | 10514 / 10514 MiB |
| 4096 | 18 s | 12.56 | 7.357 (+0.49) | 7273 | 51-56 | 787-929 / 47-51 | 1078 / 54 | 10514 / 10514 |
| 2048 | 18 s | 12.31 | 7.605 (+0.74) | 7551 | 31-41 | 724-869 / 34-50 | 983 / 42-46 | 10514 / 10514 |

- 24/24 requests HTTP 200; no error words, `err_all_nan` 0, out-of-memory 0; max 72 C; text coherent. Per-run summaries: [logs/*.summary](chinook-48/logs/); `nvidia-smi` traces: [logs/smi-*.log](chinook-48/logs/); server logs trimmed to the first 120 and last 60 lines.
- The default now picks cached TP when the plan estimate (13.05 GiB) exceeds the card (10.9 GiB), which is why it loads.
- Posted to Chinook: <https://github.com/danexpo/chinook/issues/3#issuecomment-7752640335>.

## Caveats
- Single llama-bench session per cell (2 repetitions each); Chinook one server start per chunk size.
- "33.4" is `llama-bench`'s generation number for 64 tokens after a 512-token prompt, not a served-request number.
- The `-ts 39/9` split is lopsided on purpose: it fits the VRAM, not the compute.

## Files
- [RESULTS-bench.md](RESULTS-bench.md) -- the bench's results file for all three tests
- `qwen3-coder-next/` -- scripts, every llama-bench log, the quality prompts and answers (`quality-ncmoe38/*.txt` and `.json`), server log
- `chinook-48/` -- build and run scripts, run log, per-run summaries, trimmed server logs
- DeepSeek (test 1) raw logs are in [../deepseek-v41-flash-20261214/logs-1215-48g/](../deepseek-v41-flash-20261214/logs-1215-48g/)
