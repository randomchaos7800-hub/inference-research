# DeepSeek V4.1 Flash 1214 (pruned 384->192, ISTA 1017 kept-expert list) vs 1017 Coder — cha0tikbench, 2026-12-15

2x GTX 1080 Ti (nvidia_rs), 46 GB RAM, 8 cores. GPU window 05:56-06:57 (two rounds); Qwen4 resumed, health 200.
sha256sum -c SHA256SUMS on pruned-192: all 7 OK.

## Speed (389-token prompt, 200 tokens decoded, greedy)
| Run | Prompt tok/s | Decode tok/s | Drafts |
|---|---:|---:|---|
| Strata 1017 Coder, __ldg fix (was 2.66) | 36.5 | **5.38** | - |
| Strata 1214-pruned, no DSpark, cold profile | 25.9 | 4.93 | - |
| Strata 1214-pruned, no DSpark, warm profile | 38.9 | **6.03** | - |
| Strata 1214-pruned, DSpark on | 43.3 | **6.92** | 94 rounds, 157 offered, 105 accepted (67%), 2.13 tok/round |
| llama.cpp 1215, 1214-pruned, -ncmoe 38 -ts 1,1 | 1.80 | 2.60 | - |
| llama.cpp 1215, 1214-pruned + DSpark n-max 3 | 1.33 | 2.77 | 249 offered, 115 accepted (46%) |
Strata flags: --gpus 0,1 --cpu-threads 7 --ssd-cache 34 --max-context 4096.
llama.cpp flags: -ngl 99 -c 4096 -ub 256 -fa on -t 7, with GGML_CUDA_DISABLE_FUSION=1 (see Broke).

## Quality (Strata, greedy, reasoning off) — quality/*.txt
All 6 answers correct, no loops or gibberish. 1214 found both bugs (index-1 loop start, empty-list divide-by-zero), correct Fibonacci, clear fridge explanation (slightly longer than 1017's). Minor: 1214's Fibonacci reply has no ``` fence.
Perplexity (llama-perplexity, 8x512 tokens of argparse.py): 1017 1.3987 +/- 0.033, 1214 1.4277 +/- 0.036 (+2%, within error).

## Changes (uncommitted, strata-dsv41) — strata-dsv41-uncommitted.diff
- Pascal cached-load fix written from Neon's report section 4 (no code survived in his clone; his test builds were in /tmp): rd_ro()/__ldg on weight + activation loads in ds4_iq.cu (ld2/ld4/h2f/q4k/q3k/iq1m helpers, decode_b, IQ1_M fast decode, mv/gate_up/down kernels) and ds4_gguf.cu (bf16/q8/mx GEMVs, Fetch, q8/mx blocks). decode_b gets a G flag; dq_rows_kernel's shared-memory staging uses G=false. No -dlcm=ca. Script: ldg_patch.py equivalent; pre-fix binary kept as strata-dsv41.pre-ldg.bin.
- build-dsv41-sm61 rebuilt (make, same CMakeCache: nvcc 12.9, g++-14, sm_61, Release).
- pack-1214: see pack-1214.cmd (all 7 shards incl. shard 3 = Engram, --engram-meta shard 1, --dspark-gguf, noise 128799, rank 256). ds4.txt = pack-coder's except dspark_* fields and model_dir. engram.bin byte-identical.

## Broke / caveats
- 5.38, not ~7: matches Neon's pure-__ldg 5.48; his 7.15 also had -Xptxas -dlcm=ca (costs ~10% prompt).
- llama.cpp 1215 aborts on Pascal: "too many resources requested for launch" in ggml_cuda_op_rms_norm_fused. Works with GGML_CUDA_DISABLE_FUSION=1 but slow.
- pack_gguf.py --engram only accepts the Engram as the LAST shard; 1214 has it as shard 3 — passing all shards works.
- First quality attempt failed (quality.py used Path.home() under the launcher); fixed and rerun in round 2.
