# 64 GB rerun, cha0tikbench, 2026-12-15 evening
**Comparison is 48 GB @ DDR4-3200 (morning) vs 64 GB (62 GB usable) @ DDR4-2933 (tonight).** RAM size AND speed both changed.
Scripts: t1-deepseek/run.sh, run2.sh (this morning's run.sh, __ldg only, `--ssd-cache 48`), t2-qwen3next/run-mmap.sh.
GPU windows 20:35-20:38, 20:42-20:43, 20:43-20:44; Qwen4 resumed after each.
Safety: corruption_errs 10 (brief said 9; the 10th is the scrub's count of the same bad journal block, logged at uptime 1478 s before my first run). csum-failed dmesg lines constant at 7, all that one inode, checked before and after every run. No Xid/MCE, no wedge.

## Test 1 - Strata DSV41, __ldg binary (build-dsv41-sm61), `--cpu-threads 7`
`--ssd-cache 48` accepted: 4672 slots x 10.3 MB (48.0 GB); the profile only filled 36.3 GB (read in 13.5-14.6 s), so the cap is no longer the limit. 34 GB cap was 3309 slots / 25.7 GB.

| Run | 48 GB prompt / decode | 64 GB prompt / decode | in RAM, 48 -> 64 | hits/miss per token, 48 -> 64 |
|---|---:|---:|---|---|
| 1017 Coder warm | 13.6 / 5.73 | NOT RUN (1017 GGUF shards missing from ~/models/dsv41-coder, dir mtime 14:22 today) | 85.6% | 93.6/15.8 -> n/a |
| 1214 cold | 29.2 / 4.50 | 28.1 / 4.21 | 82.3% -> 84.2% | 108.4/23.4 -> 110.9/20.9 |
| 1214 warm (run 1) | 43.2 / 7.32 | 41.2 / 7.81 | 92.4% -> 98.3% | 96.8/7.9 -> 108.8/1.9 |
| 1214 warm (run 2) | - | 39.6 / 8.27 | 97.2% | 105.5/3.0 |
| 1214 + DSpark warm | 38.7 / 5.57 | 38.8 / 6.77 | 90.3% -> 97.5% | 124.7/13.3 -> 131.2/3.3 |

DSpark at 64 GB: 104 of 142 drafts accepted (73%), 2.11 tokens a round (48 GB: 71%, 1.94).
free -g during runs: total 62, used 1, free ~47, buff/cache 13-14, available 61 (48 GB: total 46, buff/cache 11-22, available 45). Sampled in free-during*.log.
Warm run 2 started from the profile snapshot (same snapshot as this morning), not from the cold run's output.

## Test 2 - Qwen3-Coder-Next Q4_K_M, llama.cpp aa16847, llama-bench -fa on -t 7 -p 512 -n 64 -r 2

| Load | -ncmoe / -ts | 48 GB pp512 / tg64 | 64 GB pp512 / tg64 | 64 GB bench wall time |
|---|---|---:|---:|---|
| mmap | 38 / 1/1 | 97 +-12 / 27.7 | 133.2 +-0.1 / 28.25 | 38 s |
| mmap | 30 / 39/9 | 40 +-16 / 23.7 | 159.9 +-0.0 / 31.98 | 19 s |
| `-lm none` | 30 / 39/9 | 169 +-1 / 33.4 | 169.62 / 32.07 (coordinator's clean run, ~/engines/bench-quick-64g; not rerun here) | |

Caveat: the model file was already in page cache (61 GB buff/cache) from earlier runs tonight, so these load times do NOT include a cold read from NVMe. At 48 GB loads took minutes because the file paged from disk.

## Verdict
- Strata: the larger store helps warm runs. 98% of CPU-lane experts are now in RAM (was 92%), misses/token 7.9 -> 1.9, decode 7.32 -> 7.81 / 8.27 (+7-13%). Morning run-to-run noise was ~20% and tonight's two warm runs differ 6%, so the direction is real but the size is partly inside noise. DSpark gains most (5.57 -> 6.77). Cold start is unchanged (4.2-4.5) and prompt tok/s is flat, so 2933 vs 3200 MHz shows no visible penalty. Not like-for-like for the 1017 Coder (files missing).
- llama.cpp: at 64 GB mmap no longer thrashes. It is stable (+-0.1) and about 6% behind `-lm none` on prompt (159.9 vs 169.6) and 0-4% on decode (31.98 vs 32.07-33.4). mmap is now usable; `--no-mmap` is still slightly faster. Cold-cache mmap load time was not measured.
