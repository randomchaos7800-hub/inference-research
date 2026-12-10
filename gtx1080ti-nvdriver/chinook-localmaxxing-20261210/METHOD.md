# Method: LocalMaxxing Verified runs vs. our bench method

Written 2026-12-10. Sources: LocalMaxxing's published test schema (its `/api/agent-context` page), the `lmx` CLI source (built from github.com/LottoLottoLotto/localmaxxing-cli at f9218b8, MIT), and the Chinook and Strata reports in [reports/](reports/). This is how the 36 uploaded runs were taken, and how that differs from the bench method used in the earlier reports.

## 1. The two methods side by side

| Topic | LocalMaxxing "Verified run" | What we do now (bench reports) |
|---|---|---|
| Prompts | Two fixed prompts, text and SHA-256 published: `reasoning-v1` (~270 tokens in) and `code-v1` (~240 in). The server checks the hash. | Our own synthetic text: a ~11-token "short" prompt and a 4,401-token "long" filler (111 numbered sections). Strata runs add an 8-character random tag. Nothing in common with theirs. |
| Warm-up | 1-2 throw-away requests before timing (default 1). | None as a separate step. We say "the first run ramps up" and keep it in the three runs. |
| Number of runs | 3 timed requests per prompt, median reported (default). | 3 per prompt (short, long). We report all three, not a median. |
| Output length | At least 256 generated tokens, or no badge. | 128 tokens (short), 64 tokens (long). Too short for a Verified run. |
| Sampling | Temperature 0, batch 1, one request at a time. | Temperature 0, seed 1, one slot (`-np 1`). Same idea. |
| Cache control | A random "cache-bust nonce" line in front of every request; hash is computed without it. | `cache_prompt:false` (llama.cpp / Chinook), random tag (Strata). Same idea. |
| Decode speed | Measured by the client: tokens after the first, divided by first-to-last-token time of the stream. | The engine's own `timings` (`predicted_per_second`). Usually a bit higher than a client stopwatch. |
| Prefill speed | Estimated: prompt tokens / time-to-first-token, unless we send our own. For a 270-token prompt that is dominated by fixed start-up cost. | The engine's `prompt_per_second` on a 4.4K prompt (long) - a much better prefill number. |
| TTFT | Client-side, time from request to first streamed token (reasoning tokens count). | Not recorded in the Chinook reports; Strata reports use the client clock on the first delta. |
| VRAM | One optional number, peak GB. | `nvidia-smi` every 0.5 s through the namespace launcher: memory, power, temperature, SM clock, per card. We keep per-card values. |
| Power | Optional per-card watts list. | We record it (avg and peak). |
| Spec / MTP | Must send drafted tokens + accepted tokens (a mean accepted length alone does not verify). Server checks drafted/accepted against output tokens. | Sometimes: Chinook prints "68 drafted / 37 accepted", Strata gives `draft_n` / `draft_n_accepted` in `timings`. Not stored systematically. |
| Raw engine evidence | `engineTimingsRaw` (verbatim usage/timings, <= 8 KB), prompt and output samples, output hash. | Per-run `.summary` files on the bench, now copied to [logs/](logs/); MD5 of outputs in some reports. |
| Hardware description | Canonical GPU name from a fixed list, VRAM (total), CPU, RAM, OS. We are "NVIDIA GeForce GTX 1080 Ti", count 1 or 2. | Free text: "2x GTX 1080 Ti (10.9 GiB each), i7-9700K, 46 GB". Also driver (open `nvidia_rs`), PCIe x8/x8, case airflow. |
| Reproducibility fields | Engine name (fixed list), version, commit, repo, build, full launch command, context length, KV dtype, split mode, flags, quant string, HF model id + revision. | Tag, commit, cmake line, model file, flags - all in the report text and shell scripts, not in a structured form. |
| Physical sanity check | Server rejects tok/s above ~1.15x the card's memory-bandwidth ceiling (scaled by accepted length for spec). | We compare to llama.cpp and to the bandwidth number by hand. |
| Context | Free field (`contextLength`), prompts are short anyway. | 32K standard, plus 131K / 128K-token stress runs. |

## 2. What we capture that they do not

- Long-prompt behaviour: 4.4K, 31K and 128K prefill and decode. Their two prompts are about 250 tokens - they cannot show our best result (prefill at 4.4K: ~1,050 tok/s on Chinook two cards).
- Per-card temperature, power, SM clock, host RAM pressure, dmesg cleanliness, wedges and UPS trips.
- Determinism checks (same prompt x3, MD5), greedy parity against stock llama.cpp, error counters (`err_all_nan`, HTTP 500).
- Concurrency (2 and 4 streams, replicas) and context-size scaling.
- Load behaviour: load time, refusals and out-of-memory messages per card count.

None of this goes into the LocalMaxxing payload. Keep doing it; link the report in `notes` if useful.

## 3. What they require that we do not record today

| Required for Verified | Where we stand |
|---|---|
| The canonical prompt text, unchanged, batch 1 | Never used. |
| >= 256 output tokens | We stop at 128 / 64. |
| Output text sample + SHA-256 | Only in some logs. |
| Engine timings object, verbatim | Not stored verbatim. |
| Spec/MTP: drafted + accepted counts per request | Sometimes only in prose. |
| Canonical GPU name, total VRAM, CPU, RAM, OS | Free text. |
| Engine name from their list (`llama.cpp`, `strata` exist; Chinook is not listed - use `custom`) | n/a |
| Full launch command (`commandSnippet`) and, if it names a GGUF, a file that matches the HF repo | Scripts exist, but not as one copy-paste line. |
| Quantization string (<= 64 chars) and canonical hfId | We use file names. hfIds are resolved in `run-inventory.md`. |
| At least one extra metric next to decode tok/s | We have several. |

Notes on how their checks behave (tested today):

- `/api/speed-tests/dry-run` returns the Verified verdict and the issues (`verified: false`, "outputSample missing ..."). That part is reliable and our wrapper reads it.
- It also checks the model file named in the launch command against the HF repo ("modelFile": match or mismatch). Use `-m <file>` in the command and pick the matching repo.
- **Gotcha, still true:** dry-run validates less than the real submit. In July the real endpoint rejected a payload with only tok/s that the dry-run passed. The wrapper repeats the known real-only rules locally, refuses `--submit` on any problem, and submits one prompt at a time. Treat the very first real submission as the real test.
- Hardware quirk found today: a `gpus: [...]` array with one repeated GPU name collapses to `gpuCount: 1`. Use the flat form (`gpuName`, `gpuCount: 2`, `vramGb: 22` = total over both cards). Our wrapper does this.
- `lmx` medians can come out as x.5 for an even number of runs; the API wants integers. The wrapper rounds.
- `lmx` cannot switch a thinking model's reasoning off (it sends no extra body fields). Qwen4 on Strata and Chinook answers in reasoning text first; those tokens count as output, which is fine for speed, but the "answer" text is mostly reasoning. If the reasoning must be off, set it in the server launch, not the client.

## 4. What we do in our own runs from now on (applied to the 2026-12-10 rerun)

1. **Always run the two canonical prompts** (our wrapper does it) next to our own long-prompt tests. One 4.4K prefill run stays; it is where Chinook and Strata differ.
2. **Generate at least 256 tokens**; use 384 so a model that stops a little early still passes.
3. **Warm up 2 requests, time 3, report the median** (and keep the three numbers).
4. **Record engine, version, commit, repo, full launch command, KV dtype, context, split mode, spec depth and spec on/off for every run**, in one block (the wrapper takes them as options).
5. **Store the engine's `timings` verbatim** (llama-server and Strata both send it in the final stream chunk) and the drafted/accepted counters, per request, not in prose.
6. **Sample VRAM and power at 1 Hz during the timed requests** through the namespace launcher (plain `nvidia-smi` is blocked by the open driver).
7. **Use the same context (32,768) and the same card count on both engines**, and write down each engine's defaults (KV dtype: Chinook bf16 vs Strata int8; spec: Chinook adaptive depth vs Strata `--spec 2` + MTP).
8. Keep client-side TTFT in our reports too (their definition), so the numbers can be compared.
9. Keep the 4.4K / 32K / 128K runs and the per-card sensor logs: those are our edge over a two-prompt test.
