# Bench queue 2026-12-15 (before the 48 -> 64 GB RAM upgrade)

cha0tikbench: 2x GTX 1080 Ti (nvidia_rs, namespace launcher), 46 GB usable RAM, 8 cores, NVMe (Kingston NV3).
GPU windows: T1 11:26-11:35, T2 11:37-11:38 (aborted, wrong split), 11:38-12:14, 12:20-12:21, 12:22-12:23, T3 12:24-12:29.
Qwen4 resumed after every window; final health at 12:30: 200 {"status":"ok","model":"qwen4-35b-a3b","loaded":true}.
No wedge, no reboot, no Xid; Chinook max 72 C.

## Test 1 - Strata DSV41: __ldg binary vs __ldg + `-Xptxas -dlcm=ca`
Binaries: `build-dsv41-sm61/strata-dsv41` (unchanged, 05:22) and new `build-dsv41-sm61-dlcm/strata-dsv41`
(same cmake options plus `CMAKE_CUDA_FLAGS=-Xptxas -dlcm=ca`; script t1-deepseek/build-dlcm.sh).
Command: `speed.py BIN PACK 0,1`, EXTRA=`--cpu-threads 7 --ssd-cache 34 [--dspark on]`; 389-token prompt, 200 tokens greedy.
Cold = pack's expert-profile.bin removed; warm = the profile the cold run wrote. Both binaries started from the same
profile snapshots (t1-deepseek/profiles/, reuse tonight); the packs' original profiles were restored afterwards.

| Run | __ldg prompt / decode tok/s | +dlcm=ca prompt / decode | RAM store (ldg / dlcm) |
|---|---:|---:|---|
| 1017 Coder | 13.6* / **5.73** | 33.6 / **5.42** | 85.6% / 85.2% in RAM |
| 1214, no DSpark, cold | 29.2 / 4.50 | 26.9 / 4.23 | 82.3% / 81.5% |
| 1214, no DSpark, warm | 43.2 / **7.32** | 38.1 / **6.42** | 92.4% / 90.9% |
| 1214, DSpark, warm | 38.7 / 5.57 | 36.8 / 5.57 | 90.3% / 89.6% |
DSpark acceptance: ldg 96 of 135 drafts (71%), 1.94 tokens a round; dlcm 103 of 162 (64%), 2.08 tokens a round.
*first run of the day, page cache cold after the builds (RAM store read-in took 23 s vs 8-10 s later).
RAM store: 3309 slots x 10.3 MB (34.0 GB cap), 25.7 GB read in. free -g during runs: total 46, used 1, buff/cache 11-22, available 45.
Hits/misses a token (ldg): 1017 93.6/15.8, cold 108.4/23.4, warm 96.8/7.9, DSpark 124.7/13.3.

Verdict: `-dlcm=ca` did not reproduce Neon's 7.15. It is equal on the 1017 (5.42 vs 5.73/5.38) and ~12% slower warm on
the 1214 (6.42 vs 7.32), prompt 5-12% slower. Caveat: single runs, and the same __ldg binary gave 6.03 warm this morning
and 7.32 now, so run-to-run noise is ~20%; the flag is at best a wash on this box.
DSpark was slower than no DSpark this time (5.57 vs 7.32) although acceptance was fine (64-71%); this morning it was
faster (6.92 vs 6.03). DSpark rounds touch ~30% more CPU-lane experts (60.8K vs 47.8K) - likely the cost at 48 GB.

## Test 2 - Qwen3-Coder-Next 80B-A3B Q4_K_M (48.7 GB) on llama.cpp
Builds: `~/llama.cpp-new` aa16847 (Dec 7) works on sm_61 WITHOUT GGML_CUDA_DISABLE_FUSION; `~/llama.cpp-1215` 17cc846 needs it.
llama-bench: `-ngl 99 -ncmoe N -ts A/B -fa on -t 7 -p 512 -n 64`. 48 layers, ~1.03 GB experts a layer; -ncmoe N keeps
layers 0..N-1's experts on the CPU, so -ts must give the card holding layers >= N no more than ~9 of them.

| Build | Load | -ncmoe | -ts | pp512 tok/s | tg64 tok/s |
|---|---|---:|---|---:|---:|
| aa16847 | mmap | 36 | 1/1 | OOM: `allocating 12343.83 MiB on device 1: cudaMalloc failed: out of memory` | |
| aa16847 | mmap | 38 | 1/1 | 97 +- 12 | 27.7 |
| aa16847 | mmap | 34 | 41/7 | 68 +- 21 | 25.6 |
| aa16847 | mmap | 32 | 40/8 | 35 +- 15 | 22.5 |
| aa16847 | mmap | 30 | 39/9 | 40 +- 16 | 23.7 |
| aa16847 | mmap | 28 | 38/10 | OOM: `allocating 11184.20 MiB on device 0` | |
| 17cc846 + DISABLE_FUSION | mmap | 38 | 1/1 | 67 +- 20 | 24.1 |
| aa16847 | `-lm none` | 38 | 1/1 | 142 +- 1 | 28.6 |
| aa16847 | `-lm none` | 34 | 41/7 | 154 +- 1 | 31.4 |
| aa16847 | `-lm none` | 32 | 40/8 | 161 +- 1 | 32.2 |
| aa16847 | `-lm none` | **30** | **39/9** | **169 +- 1** | **33.4** |
With mmap the 48.7 GB file does not fit the 46 GB page cache: the bench page-faults at ~90-130 MB/s, loads took minutes
and results get worse the more is on the GPU. `-lm none` (llama-server: `--no-mmap`) reads the CPU experts into RAM once:
stable and fastest. Re-test mmap tonight at 64 GB.

Quality (llama-server aa16847, -ncmoe 38 -ts 1,1 -c 16384 -fa on -t 7 --jinja, mmap, temperature 0 / top_k 1; quality-ncmoe38/):
- fib: correct iterative function with a negative-n check (59 tok, 12.5 tok/s first request).
- bugfix: both bugs found (loop starts at 1; empty list divides by zero), fixed with `if not nums: return 0.0` (18.2 tok/s).
- explain: correct heat-pump explanation, one paragraph (21.7 tok/s).
- speed prompt (386 tok): 62 tok/s prompt, 23.5 tok/s decode; it noticed the request was repeated eight times.
All 3 correct, no loops or gibberish. Server load with mmap took ~6 min.

## Test 3 - Chinook two-card OOM (Qwen4-35B-A3B UD-IQ4_NL)
Build: `--fnfl-prompt-chunk` is NOT in tag v0.14.0; it landed the day after as #48 (682c2ff, on top of v0.14.0 + a docs
commit). Built 682c2ff in worktree ~/engines/chinook-0140p48 (build-sm61, -DFNFL_PASCAL=ON, cmake line as 0.9.4).
fnfl-safety state-blob-test PASS, fnfl-prompt-chunk-test 63/0. Default chunk (8192) = v0.14.0 behaviour.
Server: `CHINOOK_HOST_RESERVE_MIB=1024 llama-server -m Qwen4-35B-A3B-UD-IQ4_NL-00001-of-00002.gguf -c 32768 -np 1 -t 7 [--fnfl-prompt-chunk N]`,
raw /completion, temperature 0, seed 1. 12-08 error (v0.8.1, same flags): `load: cudaMalloc of 11708559360 bytes on device 0: out of memory`.

| Chunk | Load | Plan est GiB/card | Free before pool | Expert slots | short tg | 4.4K pp / tg | 22K pp / tg | Peak VRAM |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| default 8192 | 24 s, cached-TP | 13.05 | 6.865 GiB | 6725 | 40-53 | 865-1062 / 41-46 | 1083 / 48 | 10514 / 10514 MiB |
| 4096 | 18 s | 12.56 | 7.357 (+0.49) | 7273 | 51-56 | 787-929 / 47-51 | 1078 / 54 | 10514 / 10514 |
| 2048 | 18 s | 12.31 | 7.605 (+0.74) | 7551 | 31-41 | 724-869 / 34-50 | 983 / 42-46 | 10514 / 10514 |
24/24 requests HTTP 200; error word 0, err_all_nan 0, out-of-memory 0; max 72 C. Text coherent.
Verdict: the old OOM is gone at default settings (it chooses cached-TP when est 13.05 > 10.9 GiB). The flag frees exactly
the advertised 0.49 / 0.74 GiB, but cached-TP gives it all to the expert pool, so nvidia-smi does not drop. 4096 costs
~12% prefill at 4.4K and nothing at 22K; 2048 costs ~18% / ~9%.
