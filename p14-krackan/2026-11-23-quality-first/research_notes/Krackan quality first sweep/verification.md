# Verification of the Krackan quality-first notes

Checked 2026-11-23 against the live pages the five notes cite. Status on each item is CONFIRMED, CONTRADICTED, PARTIAL, or UNREACHABLE. The five source notes were not edited. A claim is CONFIRMED only when this pass quoted the sentence or field. Where an earlier fetch in the same pass saw a sidebar the raw file did not repeat, that is marked PARTIAL rather than restated as a new quote.

## llama.cpp PR 32704 and PR 32694

### Takeaway

CONFIRMED: both pull requests are merged. PR 32704 merged 2026-11-21T11:10:39Z as `690b87d88151dbd775bb6eff5581663688785928`. PR 32694 merged 2026-11-20T22:01:08Z as `29b52d398b294509746ec0a3f28948a3107c0213`. A 21 Nov post that still calls 32704 unmerged is describing a moment before that merge, not the state on 23 Nov.

### Cited Findings

- CONFIRMED. Title “model : inkling2_loop re-share the loop slots after the scale pass.” `state: closed`, `merged: true`, `merged_at: 2026-11-21T11:10:39Z`, `merged_by: CISC`, `merge_commit_sha: 690b87d88151dbd775bb6eff5581663688785928`, head `42fd370cf9bc758f02f39d5cdfa15822f86f23a3`, +7/−0. Body: “PPL for NVFP4 with scales (eg unsloth's) for inkling-2-mini are 130.43 (should be 7.6531)” and “ggml quants are exactly as before so it does not affect them.” — [PR 32704 API](https://api.github.com/repos/ggml-org/llama.cpp/pulls/32704); [PR page](https://github.com/ggml-org/llama.cpp/pull/32704)
- CONFIRMED. Title “Inkling 2 Mini” by pcuenca. `merged: true`, `merged_at: 2026-11-20T22:01:08Z`, `merged_by: CISC`, `merge_commit_sha: 29b52d398b294509746ec0a3f28948a3107c0213`. Body: “Supports https://huggingface.co/thinkingmachines/Inkling-2-Mini.” — [PR 32694 API](https://api.github.com/repos/ggml-org/llama.cpp/pulls/32694); [PR page](https://github.com/ggml-org/llama.cpp/pull/32694)
- `inkling.md` states those same SHAs and timestamps. That part of the note matches the API. — [inkling.md](inkling.md)

### Inferences

- Treating “unmerged PR #32704” in the 21 Nov Ubunta description inside `new-models.md` as the state on 23 Nov would be wrong. The API close time is 11:10:39Z on the same calendar day as that post.

### Gaps

- Build tags b12600 and b12611 were not re-checked against the release API.

## Inkling 2 Mini Hugging Face card

### Takeaway

CONFIRMED at the URL the notes cite. The repo exists. Org `thinkingmachines`, title “Inkling 2 Mini”, release date on the card November 20, 2026, Apache 2.0, 26.4B total / 3.4B active, looped 24-layer sparse MoE.

### Cited Findings

- CONFIRMED. Card title “# Inkling 2 Mini”. “**Model provider:** Thinking Machines Lab, Inc.” “**Date of release:** November 20, 2026.” “**License:** Apache 2.0.” Front matter `license: apache-2.0`. — [README](https://huggingface.co/thinkingmachines/Inkling-2-Mini/raw/main/README.md); [repo](https://huggingface.co/thinkingmachines/Inkling-2-Mini)
- CONFIRMED. “A 24-layer decoder-only transformer with sparse Mixture-of-Experts (MoE) feed-forward layers. The middle 12 layers run three times with shared weights, giving 48 layer applications per token from 24 layers of weights. In each layer, each token is routed to 8 of 128 experts.” “26.4B, 3.4B active.” “each extra pass through the looped layers adds about 1.0B effective active parameters. Since the model runs with three passes, there are 5.4B effective active parameters per token.” — [same README](https://huggingface.co/thinkingmachines/Inkling-2-Mini/raw/main/README.md)
- CONFIRMED, different field. Hub API `id` `thinkingmachines/Inkling-2-Mini`, `createdAt` `2026-11-17T00:26:57.000Z` (repo creation, not the card’s release sentence), `cardData.license` `apache-2.0`, `model_type` `inkling2_loop`, safetensors `total` 26388646440. — [API](https://huggingface.co/api/models/thinkingmachines/Inkling-2-Mini)

### Inferences

- 26,388,646,440 stored parameters is the 26.4B figure, not a second model. The 17 Nov API timestamp is when the repo was created, three days before the card’s release line.

### Gaps

- The vLLM recipe sentence “26B / 3.5B” was not re-opened. The card itself does not say 3.5B. The benchmark table versus Qwen3.8-27B on that card was not re-quoted in this pass.

## Named new models, and the Kolibri comparison

### Takeaway

Kolibri 1.1, its GGUF repo, and PR 32891 all exist. PR 32891 is open and not merged. The note’s gap line “#32891 was not opened” is CONTRADICTED. The Qwen3.6-35B-A3B comparison numbers are on the Aleph blog and, row by row, on the model-card table. The single label “τ-bench average 67.1 vs 63.9” is on the blog, not as a row on the model card. GLM-5.3-Flash, Kimi-K3.1-Pro, and the other named rejects have live pages. Exact GGUF gigabyte sizes for Kolibri were not in the raw GGUF README.

### Cited Findings

- CONFIRMED, Kolibri identity. Title on the blog: “Kolibri 1.1: More Efficient. More Capable.” Date line “23/11/2026”. Card table: “Total parameters | 75B (75,128,393,984)”; “Active parameters / token | 3.44B (3,439,874,304)”; “Licence | Apache 2.0”; “Release Date | 23rd of November 2026”; “Context length | 262,144 tokens native, up to 1,048,576”; “Model memory footprint: ~77.6 GB.” Training method: “Transformer with 2 dense layers followed by 48 MoE layers (384 routed experts, 6 selected per token, 1 shared expert) and 4:1 sliding-window to sparse attention.” — [blog](https://aleph-alpha.com/en/blog/kolibri-1-1/); [card README](https://huggingface.co/Aleph-Alpha/Kolibri-1.1/raw/main/README.md)
- CONFIRMED, PR 32891. Title “Kolibri-1.1 support” by hirschsn. `state: open`, `merged: false`, `merged_at: null`, `merge_commit_sha: null`, `created_at: 2026-11-23T14:48:48Z`, `updated_at: 2026-11-23T18:56:34Z`, `draft: false`, `mergeable: false`, `mergeable_state: dirty`. Body: sparse attention, K/V sharing, dense FFN prefix; new op `GGML_OP_ROUND_NVFP4` “on CPU, CUDA, and Metal backends.” Vulkan is not named. GGUF link in the body: `https://huggingface.co/Aleph-Alpha/Kolibri-1.1-GGUF`. — [PR 32891 API](https://api.github.com/repos/ggml-org/llama.cpp/pulls/32891)
- CONTRADICTED. `new-models.md` gap “#32891 was not opened” is false. The PR was opened 2026-11-23T14:48:48Z and was still open, unmerged, and `dirty` at 18:56:34Z. The GGUF README’s “until it merges” sentence is still right. — [PR 32891](https://github.com/ggml-org/llama.cpp/pull/32891); [GGUF README](https://huggingface.co/Aleph-Alpha/Kolibri-1.1-GGUF/raw/main/README.md)
- CONFIRMED, GGUF blocker and quant deltas, not the gigabyte list. GGUF README front matter `license: "apache-2.0"`. “llama.cpp can't load Kolibri 1.1 until ggml-org/llama.cpp#32891 merges; until then, build llama.cpp from that PR.” Command uses `Aleph-Alpha/Kolibri-1.1-GGUF:Q4_K_M`. Overall row versus full model: Q8_0 −0.3, Q6_K +0.3, Q5_K_M +0.1, Q4_K_M −0.7, Q4_0 −0.2, IQ4_XS −0.4, Q3_K_M −1.2, GSQ-RCO 2.25 bpw −2.6, 2.00 bpw −4.6, 1.75 bpw −9.0. — [GGUF README](https://huggingface.co/Aleph-Alpha/Kolibri-1.1-GGUF/raw/main/README.md)
- PARTIAL, Kolibri GGUF file sizes (IQ1_M 16.6 GB through Q8_0 80 GB). Those strings are not in the raw GGUF README. This pass did not re-quote a Hub file-browser sidebar. Do not treat the note’s gigabyte list as re-verified here.
- CONFIRMED, model-card rows, column order Kolibri 1.1 | Kolibri 1.0 | Qwen3.6 35B-A3B | Nemotron 3.5 Lightning. Overall 73.2 | 66.6 | 67.3 | 62.0. Overall (EN) 72.2 | 64.0 | 67.3 | 61.5. Overall (DE) 74.2 | 69.2 | 67.4 | 62.4. GPQA Diamond (EN) 87.1 | 84.7 | 82.7 | 75.0. AIME 2026 (EN) 95.8 | 95.6 | 89.2 | 86.5. Agentic Average (EN) 61.0 | 61.8 | 58.9 | 50.7. Tau2-Bench (Telecom) 93.0 | 93.9 | 98.2 | 67.0. Tau2-Bench (Retail) 70.8 | 70.8 | 71.1 | 67.8. Tau2-Bench (Airline) 76.0 | 75.3 | 75.3 | 70.0. Tau3-Bench (Banking) 28.6 | 38.7 | 10.8 | 8.5. BFCL v4 (overall) 62.7 | 60.0 | 67.1 | 66.3. TerminalBench 2.1 35.6 | 25.8 | – | 25.5. LiveCodeBench v6 93.0 | 85.4 | 81.6 | 81.1. SWE-Bench Verified 70.4 | 64.0 | 70.2 | 58.8. AA-LCR 71.0 | 64.0 | 72.7 | 62.7. LongBench Pro 65.6 | 61.8 | 68.3 | 55.0. The card’s later columns, read from the header, are Qwen3-Coder-Next 80B-A3B, Gemma 4 26B-A4B, Qwen3.8 Flash Next, GPT-OSS 120B, Mistral Small 4, Nemotron 3 Super, GLM-5.3 Flash, Qwen3.8 27B. — [card README](https://huggingface.co/Aleph-Alpha/Kolibri-1.1/raw/main/README.md)
- CONFIRMED, those comparison numbers on the blog, including the aggregate the card does not label. Blog table “τ-bench average”: Kolibri 1.1 67.1, Kolibri 1.0 69.7, Qwen3.6 35B-A3B 63.9, Nemotron 3.5 Lightning 53.3. Same blog table: BFCL v4 overall 62.7 vs 67.1; LiveCodeBench v6 93.0 vs 81.6; SWE-bench Verified 70.4 vs 70.2; Terminal-Bench 2.1 35.6 vs “–”; LongBench Pro 65.6 vs 68.3; AA-LCR 71.0 vs 72.7; AIME 2026 95.8 vs 89.2; GPQA (diamond) 87.1 vs 82.7. Cost table, GPU-h per 1,000 tasks: Kolibri 1.1 0.208 (overall 73.2), Qwen3.6 35B-A3B 0.816 (overall 67.3), Nemotron 3.5 Lightning 0.244 (overall 62.0), Gemma 4 26B-A4B IT 0.923 (65.3), Qwen3.8 Flash Next 0.925 (80.1), GLM-5.3 Flash 2.493 (80.0), Qwen3.8 27B 1.972 (77.2). Output-token table: Kolibri 1.1 8,678; Kolibri 1.0 14,723; Qwen3.6 35B-A3B 14,966. Prose: “Kolibri 1.1 uses 41% fewer output tokens per task.” Limitation: “33 % of Qwen3.6” of the plotted tokens came from calls that filled the window; without them the reduction versus Kolibri 1.0 is 30%, not 41%. Scatter alt-text on the card rounds cost to “73.2% at 0.21 GPU-hours” and “66.6% at 0.72 GPU-hours” and says “GLM-5.3 Flash (2.49) and Qwen3.8 27B (1.97).” — [blog](https://aleph-alpha.com/en/blog/kolibri-1-1/); [card README](https://huggingface.co/Aleph-Alpha/Kolibri-1.1/raw/main/README.md)
- PARTIAL on one arithmetic line in the note. “agentic average near 59.7” is 61.0 minus 1.3. The card’s Agentic Average (EN) cell is 61.0. The Q4_K_M agentic delta of −1.3 was not in the GGUF README excerpt re-read this pass, so 59.7 stays an inference, not a printed cell.
- CONFIRMED, GLM-5.3-Flash page exists. Unsloth card text: “With 320B total parameters and just 18B active parameters.” File browser: “UD-IQ1_S” “93.1 GB” and “UD-Q2_K_XL” “109 GB”. License line on that page: mit. Aleph’s column header is “GLM-5.3 Flash 320B-A18B”. The note’s “updated 28 Oct 2026” matches a page header “Published: 2026-10-28” on the same search hit; an earlier API `lastModified` in this task was 2026-10-05. Those are different fields. — [unsloth/GLM-5.3-Flash-GGUF](https://huggingface.co/unsloth/GLM-5.3-Flash-GGUF); [UD-IQ1_S tree](https://huggingface.co/unsloth/GLM-5.3-Flash-GGUF/tree/main/UD-IQ1_S); [Aleph blog](https://aleph-alpha.com/en/blog/kolibri-1-1/)
- CONFIRMED, Kimi K3.1 page exists. `moonshotai/Kimi-K3.1-Pro`, search snippet “Published: 2026-11-06”. Card text: “Kimi K3.1 Pro is an open-weight, natively multimodal agentic model” and the summary table “Total Parameters | 2.8T” and “Activated Parameters | 104B”. The note’s “~2.78T” is not the string on that table. — [moonshotai/Kimi-K3.1-Pro](https://huggingface.co/moonshotai/Kimi-K3.1-Pro)
- PARTIAL, Hy4, ERNIE 5.5, DeepSeek V4.1, MiniMax M3.1, Nemotron 3.5 Lightning, Edge0. Earlier fetches in this task opened API or search snippets and did not 404: `tencent/Hy4-flash` (“220B total parameters … 12B active”, snippet dated 2026-11-20); `baidu/ERNIE-5.5-Flash-Base-BF16` (“280B total parameters and 14B activated”, snippet dated 2026-11-10); `deepseek-ai/DeepSeek-V4.1-Flash` (“552B backbone parameters”, snippet dated 2026-10-17); `MiniMaxAI/MiniMax-M3.1-Flash` (“Approximately 428B total; 23B activated”, snippet dated 2026-10-25); `nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16` (API id existed; safetensors total 31,577,937,344; `license_name` `openmdw-1.1`; `lastModified` 2026-08-24T23:46:27.000Z); `Edge0/Edge0-145B-q3k` (API id existed, `createdAt` 2026-11-11, `license_name` `edge0-community-model-1.0`, `base_model` `Qwen/Qwen3.8-Flash-Next`). Those README bodies were not re-opened after the context compaction, so param prose beyond the quoted snippets stays PARTIAL. The note’s “BF16 card touched 13 Nov 2026” for Nemotron is not the API `lastModified` seen (2026-08-24). — [Hy4-flash](https://huggingface.co/tencent/Hy4-flash); [ERNIE base](https://huggingface.co/baidu/ERNIE-5.5-Flash-Base-BF16); [DeepSeek-V4.1-Flash](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash); [MiniMax-M3.1-Flash](https://huggingface.co/MiniMaxAI/MiniMax-M3.1-Flash); [Nemotron Lightning API](https://huggingface.co/api/models/nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16); [Edge0 q3k API](https://huggingface.co/api/models/Edge0/Edge0-145B-q3k)
- PARTIAL, Hy4 GGUF sizes “IQ2 135 GB, Q3_K 155 GB, Q4_K_M 168 GB”. Not re-opened on a primary GGUF page this pass. The note cites secondary write-ups for those sizes.
- PARTIAL, Edge0 “145B / 10.12B” and “Q3_K 40.81 GiB”. The Edge0 API `gguf.total` seen earlier was 4,947,698,560, which is not a 145B parameter count. The marketing README and `edge0.ai` page were not re-fetched, so the 145B sentence is UNVERIFIED against those pages in this write-up.

### Inferences

- The model card’s Agentic Average (EN) of 61.0 vs 58.9 is a different aggregate from the blog’s τ-bench average of 67.1 vs 63.9. Both are printed. Quoting one as the other would be a mis-cite. The note cites the blog for 67.1 vs 63.9, and that cell is there.
- Nemotron’s product name says 30B. The safetensors total on the API is about 31.58B. The note already records a quantizer count of 31.6B. The name and the tensor total are both on the record; they are not the same number.

### Gaps

- Hy4 flash PR 32517, ERNIE PR 31925, and the Unsloth GLM llama.cpp PR number were not re-opened.
- No independent (non-Aleph) tau-bench or SWE-bench number for Kolibri 1.1 was fetched.
- Kolibri GGUF gigabyte sizes remain unverified against a file listing in this write-up.

## Qwen3.8-27B and the Qwen3.8 MoEs the notes name

### Takeaway

CONFIRMED: `Qwen/Qwen3.8-27B` exists, Apache-2.0, one MTP layer in `config.json`. CONFIRMED: `Qwen/Qwen3.8-35B-A3B` returns 404. CONFIRMED: `Qwen/Qwen3.8-2.4T-A95B` and `Qwen/Qwen3.8-Flash-Next` exist and are the official MoEs the API returns. The note’s calendar days (14 Aug, 12 Aug) were not on the API `createdAt` fields.

### Cited Findings

- CONFIRMED, 27B exists. API `id` `Qwen/Qwen3.8-27B`, `pipeline_tag` `image-text-to-text`, `cardData.license` `apache-2.0`, `architectures` `Qwen3_5ForConditionalGeneration`, `model_type` `qwen3_5`, tags include `qwen3_5`. `createdAt` `2026-08-05T08:22:59.000Z`. `lastModified` `2026-11-07T04:42:17.000Z`. Safetensors `BF16` 27781427952, `total` 27781427952. — [API](https://huggingface.co/api/models/Qwen/Qwen3.8-27B); [repo](https://huggingface.co/Qwen/Qwen3.8-27B)
- CONFIRMED, MTP. `config.json` `text_config.mtp_num_hidden_layers` is 1, `mtp_use_dedicated_embeddings` is false, `num_hidden_layers` is 64, `max_position_embeddings` is 262144, `layer_types` repeats three `linear_attention` then one `full_attention`. — [config.json](https://huggingface.co/Qwen/Qwen3.8-27B/raw/main/config.json)
- CONFIRMED, template behavior that the notes describe. The API chat template defaults `reasoning_effort` to `xhigh`, injects an instruction only for `xhigh` and `low`, raises “System message must be at the beginning.”, and on `enable_thinking` false emits an empty think block rather than raising. — [API chat template](https://huggingface.co/api/models/Qwen/Qwen3.8-27B)
- CONTRADICTED as a model, which is what the note already says. `https://huggingface.co/Qwen/Qwen3.8-35B-A3B` returned “404 – Hugging Face” / “Sorry, we can't find the page you are looking for.” There is no official repo at that id. — [404](https://huggingface.co/Qwen/Qwen3.8-35B-A3B)
- CONFIRMED, official text MoE exists. API `id` `Qwen/Qwen3.8-2.4T-A95B`, `createdAt` `2026-08-08T01:50:52.000Z`, `lastModified` `2026-11-07T04:46:47.000Z`, `license` `other`, `license_name` `qwen3.8-max`, `model_type` `qwen3_5_moe_text`, `num_experts` 512, `num_experts_per_tok` 10, safetensors total 2446182725504. Chat template: `enable_thinking` false raises “Disabling thinking is not supported.” — [API](https://huggingface.co/api/models/Qwen/Qwen3.8-2.4T-A95B)
- CONFIRMED, official Flash-Next exists. API `id` `Qwen/Qwen3.8-Flash-Next`, `createdAt` `2026-08-24T08:24:59.000Z`, `lastModified` `2026-11-07T04:42:40.000Z`, `gated` `auto`, `license_name` `qwen-community-1.0`, `model_type` `qwen4_exp`, `architectures` `Qwen4ExpForConditionalGeneration`, safetensors total 179999981459. — [API](https://huggingface.co/api/models/Qwen/Qwen3.8-Flash-Next)
- PARTIAL, the note’s “125B with 6B activated, plus 51B n-gram”. Not in the API fields above. Aleph’s blog labels the column “Qwen3.8 Flash Next 125B-A6B”, which is Aleph’s header, not Qwen’s README. — [Aleph blog](https://aleph-alpha.com/en/blog/kolibri-1-1/)
- PARTIAL, open-weights calendar. The note’s 2026-08-14 (27B) and 2026-08-12 (2.4T) come from the QwenLM/Qwen3.8 README news list, which was not re-fetched. API `createdAt` is 2026-08-05 for the 27B repo and 2026-08-08 for the 2.4T repo. Those timestamps are repo creation, not a news-list date. — [27B API](https://huggingface.co/api/models/Qwen/Qwen3.8-27B); [2.4T API](https://huggingface.co/api/models/Qwen/Qwen3.8-2.4T-A95B)
- PARTIAL, Hub sidebar “28B params”. Not in the API JSON. Safetensors total is 27,781,427,952. The card sentence “Number of Parameters: 27B” was not re-read from the README body.

### Inferences

- “No official Qwen3.8-35B-A3B” is the finding the 404 supports. Community repos (`empero-ai`, `whittleOrg`) were not re-opened this pass; the note already marks them as not Qwen.
- The 2.4T template refuses `enable_thinking: false`. The 27B template accepts it. A host that says “Qwen 3.8 cannot disable thinking” can be true of the 2.4T weights and false of the 27B weights.

### Gaps

- QwenLM/Qwen3.8 README news dates were not re-opened, so 14 Aug and 12 Aug stay unverified here.
- Flash-Next active-parameter prose on Qwen’s own README was not opened.
- The 27B card’s vendor benchmark table (Terminal Bench 73.0, SWE-bench Pro 61.7) was not re-quoted from the README body.

## llama.cpp PR 31323

### Takeaway

CONFIRMED: merged 2026-11-14T22:36:59Z as `d8f30a5b6db907110b6f8d67c2f84c1443b871ef`. The PR body says it was tested on Strix Halo and an R9700. It does not name an 860M, 890M, or 780M, and the body has plots rather than a tok/s table.

### Cited Findings

- CONFIRMED. Title “vulkan: optimize prompt processing Flash Attention for RDNA3 and RDNA4” by 0cc4m. `merged: true`, `merged_at: 2026-11-14T22:36:59Z`, `merged_by: ngxson`, `merge_commit_sha: d8f30a5b6db907110b6f8d67c2f84c1443b871ef`. Body: “This is a compilation of optimizations of the coopmat1 Flash Attention prompt processing path for RDNA3 and RDNA4 (tested on Strix Halo and R9700).” Also: “Use 32-row tiles instead of 16 on Strix Halo” and the flipped shader “Handles head sizes <= 256”. Benchmark plots are images (`qwen-depth-8060s`, `qwen-depth-r9700`, `speedup-heatmap`). No numeric tok/s table is in the body text. — [PR 31323 API](https://api.github.com/repos/ggml-org/llama.cpp/pulls/31323); [PR page](https://github.com/ggml-org/llama.cpp/pull/31323)

### Inferences

- `vulkan-npu.md` is right that this merge is the November RDNA3/RDNA4 prefill change and that its measured machines are Strix Halo and R9700, not Krackan.

### Gaps

- Plot pixel values were not transcribed. The PR text does not contain them.

## Thinking on versus off, 74.5% versus 39.2%

### Takeaway

CONFIRMED on the page `thinking.md` cites. SWE-bench Pro hard 51 is 39.2% with thinking off and 74.5% at `xhigh`. Terminal-Bench 2.1 on the shared 83-task slice is 41.0% versus 54.2%. The page also says “about 4.5×” and, separately, “about 4×”.

### Cited Findings

- CONFIRMED. Table header “Qwen3.8-27B | Qwen3.8-27B, `xhigh` thinking | Qwen3.8-27B-pi-adapted | Qwen3.8-27B-pi-adapted, `xhigh` thinking”. Cells: “SWE-bench Pro (hard 51) | 39.2% | 74.5% | 64.7% | 74.5%” and “Terminal-Bench 2.1 | 41.0% | 54.2% | 56.6% | 56.6%”. “On Terminal-Bench 2.1 the four runs are compared on the 83 tasks all of them graded.” “Thinking runs use the template's default reasoning effort (`xhigh`) and up to 32k output tokens per model call.” — [harness-hub README](https://huggingface.co/harness-hub/Qwen3.8-27B-pi-adapted/raw/main/README.md)
- CONFIRMED, the paired cut is a different task set. “SWE-bench Pro (hard 51) | 51 | 39.2% | 64.7% | +25.5 ± 14.2 | 15 / 2 (p = 0.0023)” and “Terminal-Bench 2.1 | 86 | 39.5% | 55.8% | +16.3 ± 9.1 | 16 / 2 (p = 0.0013)”. The 39.5% / 86-task line is thinking-off base versus adapter, not the 41.0% four-way slice. — [same README](https://huggingface.co/harness-hub/Qwen3.8-27B-pi-adapted/raw/main/README.md)
- CONFIRMED, both multipliers are on the page. “generating about 4.5× fewer tokens” and “at about 4.5× the tokens”. Later: “with it on, it generates about 4× more tokens for at most a few more solved tasks.” The 16k correction: an earlier card said 64.7% base and 66.7% adapter with thinking on; “We reran both with the 32k cap used everywhere else; the numbers above (74.5% for both) are the corrected ones. Thinking-off results were not affected.” — [same README](https://huggingface.co/harness-hub/Qwen3.8-27B-pi-adapted/raw/main/README.md)

### Inferences

- `thinking.md` using both “4×” and “4.5×” matches the page. They are different sentences on that card, not a conflict between the five notes.
- Qwen’s own Terminal-Bench 73.0 was not re-read from the 27B README in this pass. The pi card does not present 73.0, so that vendor number still cannot be lined up against 54.2 from this page alone.

### Gaps

- Token medians 48.8k / 9.4k and 16.5k / 3.7k were not re-matched in the excerpt. They are not contradicted; they are simply outside the lines this pattern returned.
- TokenWatt’s 60.6% → 58.9% first-try result was not re-opened.

## NPU: FastFlowLM and Krackan / Ryzen AI 7 350

### Takeaway

PARTIAL for the SKU the note needs. The FastFlowLM Linux page lists “300-series | Kraken Point, Strix Point | Supported”. It does not say “Krackan”, “Krackan Point”, or “Ryzen AI 7 350”. The spelling on the page is “Kraken Point”.

### Cited Findings

- PARTIAL. Page title “Get Started (Linux) · FastFlowLM” and “# Linux NPU Support”. “**Date:** March 5, 2026”. Table: “Max 300-series | Strix Halo | Supported”; “300-series | Kraken Point, Strix Point | Supported”; “400-series | Gorgon Point | Supported”; “Z2 Extreme | Handheld devices | Supported”. “Ryzen AI 7000 / 8000 / 200-series chips have XDNA1, which is not supported.” Requirements: “NPU firmware | Version 1.1.0.0 or later” and “Kernel 7.0+ with `amdxdna`, or `amdxdna-dkms`”. — [FastFlowLM Linux](https://fastflowlm.com/docs/install_lin/)
- The Lemonade Linux NPU page linked from that doc (`https://lemonade-server.ai/flm_npu_linux.html`) was not fetched. Support for the PRO 350 is UNVERIFIED on Lemonade’s own page.

### Inferences

- `vulkan-npu.md` writing “Kraken/Krackan Point” adds a spelling the FastFlowLM table does not use. The table supports a 300-series codename “Kraken Point”. It does not name the ThinkPad SKU.

### Gaps

- No sentence on this page maps Kraken Point to Ryzen AI 7 350 or to gfx1152.
- No tok/s for a Ryzen AI 7 PRO 350 NPU was on the page.

## power_dpm_force_performance_level on 890M and 840M

### Takeaway

CONFIRMED on discussion #27051. The 890M `high` setting is about double the `auto` decode rate. The 840M comment, on a machine the author labels Kracken / Ryzen AI 340 / gfx1152, does not show that doubling. Neither post is an 860M or a Ryzen AI 7 PRO 350.

### Cited Findings

- CONFIRMED, 890M. Discussion title “Strix Point (Radeon 890M): `power_dpm_force_performance_level=high` roughly doubles generation throughput”, #27051. “**Environment:** AMD Ryzen AI 9 HX 370 w/ Radeon 890M (Strix Point), PCI ID 1002:150e rev c1. Vulkan device AMD Radeon 890M Graphics (RADV STRIX1), Mesa 26.0.3-1ubuntu1”. “With auto (default): tg128 3.21–3.32 tok/s, pp512 81.58 tok/s.” “With high set: tg128 7.01 ± 0.02 tok/s, pp512 93.54 ± 0.15 tok/s”. “Measured on Strix Point only”. A separate sentence in the same post says cache residency was “3.21 tok/s cold vs. 3.32 tok/s cached”. — [discussion #27051](https://github.com/ggml-org/llama.cpp/discussions/27051)
- CONFIRMED, 840M, different SKU. Comment text: “Kracken; Ryzen AI 340 / 840m (gfx1152), uma is 48gb single-channel”. Device “AMD Radeon 840M Graphics (RADV KRACKAN1)”. Table labels `qwen35moe 35B.A3B Q8_0`, 18.42 GiB. `auto`: pp512 134.18 ± 1.58, tg128 11.15 ± 0.07. `high`: pp512 141.04 ± 1.20, tg128 10.88 ± 0.06. “if anything, it pushes throughput up for processing and down for generation.” The bench command names `jashepp/Ornith-1.0-35B-A3B-MXFP4_MOE_Hybrid-Imatrix-GGUF:IMATRIX`. — [same discussion](https://github.com/ggml-org/llama.cpp/discussions/27051)
- PARTIAL, the 60-rep soak “tg128 7.12 ± 0.04”, idle 2.71 W versus 5.30 W, and `profile_peak` 6.93 tok/s at 78–88 W. Those sentences are in `vulkan-npu.md` and were on the page in the earlier read of this task. The pattern search this pass returned the 7.01 / 3.21 / 93.54 lines and did not re-print the soak and watt lines, so they are not re-quoted here.

### Inferences

- Copying the 890M “roughly doubles” result onto a Krackan 860M is not what this thread measured. The only gfx1152 row is the 840M single-channel comment, and there tg went from 11.15 to 10.88.

### Gaps

- No `power_dpm_force_performance_level` measurement on an 860M or a Ryzen AI 7 PRO 350 is in the thread excerpt.
- The discussion date “Aug 14, 2026” is the note’s date. This pass did not re-read the GitHub timestamp widget, only the post body.

## Internal contradictions between the five notes

### Takeaway

The five files do not disagree about PR 32704’s final state. They do disagree, or speak past each other, on whether PR 32891 had been opened, on the NPU codename spelling, and on which Kolibri aggregate is “the” Qwen3.6 comparison. Several other pairs look like contradictions and are two fields on the same page.

### Cited Findings

- PR 32704. `inkling.md` says merged 2026-11-21T11:10:39Z. `new-models.md` quotes a 21 Nov post that ran “mainline llama.cpp plus unmerged PR #32704”. The API merged time is that same morning. The post can be true of the author’s run and stale as a description of master later that day. Not a standing conflict once the clock is included. — [PR 32704](https://github.com/ggml-org/llama.cpp/pull/32704); [new-models.md](new-models.md); [inkling.md](inkling.md)
- PR 32891. `new-models.md` says both “build from #32891 until it merges” and, in the gaps, “#32891 was not opened”. The API shows it open since 2026-11-23T14:48:48Z and not merged. The gap line is the one that is wrong. — [PR 32891](https://github.com/ggml-org/llama.cpp/pull/32891)
- NPU name. `vulkan-npu.md` takeaway says FastFlowLM lists “Kraken/Krackan Point”. The FastFlowLM table cell is “Kraken Point, Strix Point”. — [FastFlowLM](https://fastflowlm.com/docs/install_lin/); [vulkan-npu.md](vulkan-npu.md)
- Kolibri versus Qwen3.6. The blog prints τ-bench average 67.1 vs 63.9. The model card prints Agentic Average (EN) 61.0 vs 58.9 and does not contain a row named τ-bench average. `new-models.md` cites both URLs for the 67.1 figure. The 67.1 figure is the blog’s. — [blog](https://aleph-alpha.com/en/blog/kolibri-1-1/); [card](https://huggingface.co/Aleph-Alpha/Kolibri-1.1/raw/main/README.md)
- Inkling parameter wording. The card says “26.4B, 3.4B active” and the Hub safetensors total is 26,388,646,440. `inkling.md` already flags a vLLM page that says 26B / 3.5B. The card and the safetensors total agree with 26.4B. — [Inkling README](https://huggingface.co/thinkingmachines/Inkling-2-Mini/raw/main/README.md); [API](https://huggingface.co/api/models/thinkingmachines/Inkling-2-Mini)
- Qwen size wording. Safetensors total 27,781,427,952 and license `apache-2.0` are the API fields. A “28B” Hub sidebar was not in that JSON. `qwen38.md` already records card 27B versus Hub 28B as unresolved. — [27B API](https://huggingface.co/api/models/Qwen/Qwen3.8-27B)
- Thinking token multiplier. The pi card says both “about 4.5×” and “about 4×”. `thinking.md` uses both. Both sentences are on the card. — [pi README](https://huggingface.co/harness-hub/Qwen3.8-27B-pi-adapted/raw/main/README.md)
- 840M versus the laptop in the notes. `vulkan-npu.md` scopes the machine as Ryzen AI 7 PRO 350 / 860M. The only Krackan `power_dpm` row is “Ryzen AI 340 / 840m (gfx1152)” and the author spells it “Kracken”. The numbers match the note. The SKU is not the PRO 350. — [discussion #27051](https://github.com/ggml-org/llama.cpp/discussions/27051)

### Inferences

- None of these require a replacement model or a replacement PR. The corrections are: 32891 is open and dirty, not “not opened”; FastFlowLM says Kraken Point and does not name the 350; the τ-bench average lives on the blog; the 890M doubling was not measured on the 840M or on an 860M.

### Gaps

- Pages named in the notes and not re-opened here stay PARTIAL even when an earlier segment of this task had fetched them: QwenLM/Qwen3.8 README dates, Kolibri GGUF gigabyte sidebar, Hy4/ERNIE/DeepSeek/MiniMax/Edge0 README bodies, Lemonade’s own NPU page, and the 7.12 tok/s soak line.
