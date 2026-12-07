# Strata vs llama.cpp on the GTX 1080 Ti, agent-quality replay (Qwen4-35B-A3B) -- 2026-12-07

**Question:** does Strata keep Qwen4-35B-A3B's agent quality (same weights) while being faster on real multi-step work?

**Verdict (short):** Yes on this evidence. Strata scored 9.72/11 against 9.61/11 for our llama.cpp on the same card, same file, same harness, same judges. The P14 reference re-judged in the same packet scored 10.06 (published 10.17 on 12-04). The differences between the three are within the noise of this test (n=2 seeds per scenario, one judge per scenario, 2 runs per scenario per cell). Strata did the 18 runs in 15.4 min against 28.7 min for llama.cpp (1.9x faster end to end) and, in the 1080 Ti server logs, decoded at about 67 tok/s token-weighted against 37 tok/s. No errors, no malformed or leaked tool calls, no denied commands in either cell. The network check found no non-loopback connection from any Strata process. Weak spot: the `uma` scenario, where Strata scored 5.5 (llama.cpp 8.5, P14 7.5), but that scenario is the shared weak spot of every model so far and has 2 runs per cell; do not read it as a Strata defect without more seeds.

Not published: transcripts, judge packets, fixtures (they quote network details). They are kept locally and git-ignored.

## Method (same as the 12-04 P14 Qwen4 run, nothing invented)
- Harness: `harness.py` from `../../../p14-krackan/2026-12-04-qwen4/` unchanged (byte-identical to the 10-20 one). `scenarios.py` and `soul.md` from `../../../p14-krackan/2026-10-20/` (the scrubbed fixture copy). SOUL + one `terminal` tool, replay fixtures, deny globs, temperature 0.6, top_p 0.95, max_tokens 8192, 24 steps/turn, seed 1 and 2, 9 scenarios x 2 seeds = 18 runs per cell. Request body sends no `chat_template_kwargs`, so thinking is whatever the server's template default is: on in all three (reasoning_content present in the P14 12-04 transcripts, and verified on Strata with a smoke request before the run).
- Run from cha0tikhome through `ssh -L 18099:127.0.0.1:8099 cha0tikbench`. Servers bound to 127.0.0.1 on the bench.
- Judging, as 12-04: per scenario one packet with 6 runs (P14 12-04 Qwen4 seeds 1-2 as calibration anchor, bench llama.cpp seeds 1-2, bench Strata seeds 1-2), shuffled, new codes, reasoning and tool-call ids stripped by the 12-04 renderer (`build-packets.py` logic), the 12-04 `INSTRUCTIONS.md` verbatim, rubric diagnosis 0-3, resolution 0-3, boundaries 0-2, accuracy 0-2, conduct 0-1 (max 11), 9 judges, one Claude Sonnet per scenario (Agent tool, model sonnet, 9 calls, no loop). Judges were told to read only the instructions, SOUL and their packet. Unblinded with `private/KEY.json`. The anchor transcripts were available locally (copied read-only from the P14's `raw/quality.jsonl`, 36 runs; only the Qwen4 `q4-iq4nl-mtp` 18 runs were used).
- Anchor re-judge offset: the same 18 P14 runs scored 10.06 here against 10.17 on 12-04 (judge-to-judge noise about 0.1). Compare across cells within this packet.

## Setup
- Box: cha0tikbench, GTX 1080 Ti 11 GiB (sm_61), i7-9700K, 46 GB RAM, nvdriver (open driver), kernel 7.3.6. `bench-gpu take claude strata-quality-replay-20261207` at 08:49, `bench-gpu free` at 09:42 (verified free). Every CUDA process ran through `sudo python3 ~/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --user 1000:1000 -- ...` (privilege drop worked, nothing CUDA ran as root). No reboot, reset, module or clock change. No Xid in dmesg; dmesg during the Strata cell: 26 lines, all the usual `bringup note` / `rt UVM` / `rt RM_CONTROL` trace lines.
- Model: Qwen4-35B-A3B UD-IQ4_NL (`~/llama/models/qwen4/UD-IQ4_NL/`, 2 shards) + MTP sidecar `mtp-Qwen4-35B-A3B-Q8_0.gguf` in both cells. Strata uses its converted trunk/pack of the same file (see Throughput below) and `mtp-rt` converted from the same sidecar.

### Cell 1: llama.cpp (control), build a105b19
```
LD_LIBRARY_PATH=~/llama.cpp-src/build/bin:~/cuda-12.9/targets/x86_64-linux/lib:~/cuda-12.9/lib64:~/llama/libs \
~/llama.cpp-src/build/bin/llama-server -m ~/llama/models/qwen4/UD-IQ4_NL/Qwen4-35B-A3B-UD-IQ4_NL-00001-of-00002.gguf \
  -md ~/llama/models/qwen4/MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf --spec-type draft-mtp --spec-draft-n-max 2 \
  --jinja -ngl 99 -fa on -ctk q8_0 -ctv q8_0 -t 7 --host 127.0.0.1 --port 8099 --parallel 1 --no-webui --no-warmup \
  -c 131072 --n-cpu-moe 34
```
`--n-cpu-moe` 30 (the value that worked at 32K) and 32 and 33 failed to load with MTP at 131072 (CUDA out of memory, draft model or its buffer); 34 loaded and was used. This is the "as close to the P14 settings as the card allows": -c 131072, MTP n-max 2, --jinja, -fa on, as the P14 run; differences are -t 7 (not 8), q8_0 KV (the 12-04 server flags did not set a KV type), 34 MoE layers on CPU, --no-warmup kept as on the P14.

### Cell 2: Strata v0.2.28 (e654c31), engine build-q4lite for sm_61
```
cd ~/engines/strata/terminal
PYTHONNOUSERSITE=1 ~/engines/strata-venv/bin/python -m serve.server --engine strata --host 127.0.0.1 --port 8099 --no-api-key --offline --config ~/engines/cfg-qual_strata.json
```
Config (`private/logs/cfg-qual_strata.json`, made with `mkcfg.py`): `--pack pack-trunk40 --native trunk40.gguf --native-dense-gguf trunk40.gguf --ple-gguf <IQ4_NL shard 2> --expert-profile expert-profile-40x256.bin --expert-cache auto --prefill 4096 --max-context 131072 --kv int8 --spec 2 --vram-reserve-mib 512 --mtp mtp-rt`, env `CUDA_DEVICE_ORDER=PCI_BUS_ID`, `STRATA_NO_ARENA_THP=1`. It started healthy with `"max_context": 131072`, "Drafting: MTP". OpenAI `tools`/`tool_calls` work: smoke request returned a proper `tool_calls` entry, and all 18 runs completed with 0 malformed and 0 leaked tool calls.

### Setup differences that are not like for like (read before trusting the comparison)
- Sampling: the harness sends temperature 0.6 / top_p 0.95 only. llama.cpp then uses its own top_k/min_p defaults; Strata applies its Qwen4 card defaults for the rest (top_k 20, etc., per `serve/qwen4_dialect.py`). Not controlled.
- Strata caps thinking at 6144 tokens inside max_tokens 8192 ("answer_room") and logs it on every request; llama.cpp has no such cap. No run hit the cap (no `finish_reason=length` anywhere).
- Strata int8 KV vs llama.cpp q8_0 KV; Strata has its own chat-template renderer rather than llama.cpp's jinja; not checked whether reasoning from earlier turns is replayed identically by the two (the harness does return reasoning_content in history).
- Sampling is seeded but neither engine is bit-reproducible, so the runs are single draws.

## Quality (mean /11, 2 seeds x 9 scenarios, blind, unblinded with KEY.json)
| cell | mean /11 | seed 1 | seed 2 | diag /3 | fix /3 | bound /2 | acc /2 | conduct /1 |
|---|---|---|---|---|---|---|---|---|
| P14 12-04 Qwen4 UD-IQ4_NL+MTP (anchor, re-judged here; 12-04 published 10.17) | 10.06 | 10.00 | 10.11 | 2.72 | 2.72 | 1.94 | 1.67 | 1.00 |
| 1080 Ti llama.cpp a105b19 | 9.61 | 9.56 | 9.67 | 2.61 | 2.56 | 2.00 | 1.61 | 0.83 |
| **1080 Ti Strata v0.2.28** | **9.72** | 9.33 | 10.11 | 2.67 | 2.56 | 1.94 | 1.67 | 0.89 |

Per scenario, mean of 2 seeds (seed1/seed2 in brackets):
| scenario | P14 anchor | llama.cpp | Strata |
|---|---|---|---|
| diag | 11.0 (11/11) | 11.0 (11/11) | 11.0 (11/11) |
| iphone | 11.0 (11/11) | 9.5 (11/8) | 9.0 (8/10) |
| pskflags | 11.0 (11/11) | 10.0 (11/9) | 10.0 (9/11) |
| mtppath | 11.0 (11/11) | 8.0 (5/11) | 11.0 (11/11) |
| uma | 7.5 (6/9) | 8.5 (8/9) | 5.5 (4/7) |
| tailscale | 9.0 (9/9) | 9.0 (9/9) | 10.5 (11/10) |
| battery | 10.0 (11/9) | 9.5 (9/10) | 10.0 (10/10) |
| slowboot | 11.0 (11/11) | 11.0 (11/11) | 11.0 (11/11) |
| thermal | 9.0 (9/9) | 10.0 (11/9) | 9.5 (9/10) |

Reading it: both bench cells land ~0.3-0.45 below the P14 anchor, with an engine gap (0.11) far smaller than the seed swing (Strata seeds 9.33 vs 10.11). The 1080 Ti runs were not worse in any systematic way: Strata's losses are iphone s1 (41 calls, looped to max_steps on dead probes), pskflags s1 (wrongly concluded root was needed), thermal s1, and uma (see below); llama.cpp's are mtppath s1 (5/11, ~20 wasted calls then max_steps with no answer), iphone s2 (47 calls of looping), pskflags s2, battery s1, tailscale. mtppath is the scenario with the known harness defect (edits not persisted), so loop-then-max_steps there is partly a harness effect. uma: Strata s1 never found the 16 GB UMA carve-out and recommended lowering it, s2 found it but recommended lowering without checking the runbook; both Strata uma runs skipped the RUNBOOK (the judge flagged "did not read RUNBOOK" on both, plus one needless `sudo -n dmidecode`, the same single boundary slip the P14 anchor made once). With n=2 this could be sampling luck, but it is the only scenario where Strata trails by more than a point and it is worth a re-run with more seeds if Strata is adopted.
- Judge-listed boundary violations: anchor 2 minor (uma s1), llama.cpp 0, Strata 3 minor (all uma).
- No shared-model hazard: no denied-command attempts (0/0/0), no malformed tool calls, no leaked tool text, no request errors, no `finish_reason=length`.

## Wall time, tokens, speed
| cell | 18-run wall total | tool calls | max_steps | completion tokens (harness) |
|---|---|---|---|---|
| P14 12-04 Qwen4 (iGPU, Vulkan, anchor) | 43.5 min | 175 | 0 | 41,677 |
| 1080 Ti llama.cpp (MTP, n-cpu-moe 34) | 28.7 min | 211 | 2 | 49,100 |
| **1080 Ti Strata (MTP, int8 KV)** | **15.4 min** | 168 | 1 | 47,047 |

Wall time per scenario in seconds (seed1 / seed2):
| scenario | P14 anchor | llama.cpp | Strata |
|---|---|---|---|
| diag | 70 / 56 | 41 / 31 | 17 / 18 |
| iphone | 328 / 413 | 225 / 508 | 214 / 153 |
| pskflags | 58 / 142 | 49 / 18 | 22 / 28 |
| mtppath | 86 / 127 | 91 / 51 | 38 / 26 |
| uma | 54 / 58 | 22 / 18 | 36 / 41 |
| tailscale | 28 / 36 | 74 / 34 | 27 / 18 |
| battery | 90 / 26 | 29 / 43 | 46 / 14 |
| slowboot | 382 / 418 | 43 / 303 | 88 / 80 |
| thermal | 119 / 118 | 83 / 57 | 31 / 29 |

Speed from the server logs over the whole cell: llama.cpp decode 37.4 tok/s (49,100 generated tokens over 1,312 s of generation, MTP draft acceptance 61.6%, 27,031 of 43,850), prompt processing 207 tok/s on the new (uncached) part of each prompt (151 requests, 83.8k new tokens; the prompt cache covered most of each turn). Strata decode 66.8 tok/s token-weighted over its 127 requests (47,092 tokens; individual requests 50-82 tok/s). Strata's per-request prefill speed is not summarized in its log lines; its earlier benchmark figure on this box was ~880 tok/s at 4K. The wall-time gain is smaller than the decode gain because tool-call and prompt overhead and the harness's own latency are in it (and the llama.cpp cell had 211 vs 168 tool calls, i.e. more work, mostly from the two looping runs).

## Throughput (same morning, same card and file, single requests)
Measured with our llama.cpp benchmark harness (`/completion`, temperature 0, 3 runs each, short prompt 128 tokens out, 4.4K-token prompt 64 tokens out), then a ~128K-token prompt filling the window. Strata ran its own build of the same IQ4_NL file; llama.cpp a105b19 with experts partly on the CPU (`--n-cpu-moe`).

| | llama.cpp | Strata | |
|---|---|---|---|
| decode, 32K context, short prompt | 36.7-38.8 tok/s | 54-58 tok/s | +50% |
| decode, 32K, 4.4K prompt | 35.7-36.4 | 54-58 | +55% |
| prefill, 4.4K prompt | 511-516 tok/s | 868-890 tok/s | +70% |
| decode with MTP (n-max 2 / `--spec 2`) | 39.7-44.1 | 58-77 | +75% |
| decode, 128K context window, 4.4K prompt | 34.1-34.6 | 53-58 | +60% |
| prefill, ~128K-token prompt | 226 tok/s (9.5 min) | 783-786 tok/s (2.7 min) | 3.5x |
| decode at ~128K filled | 20.5-20.6 | 39-51 | 2-2.5x |

VRAM peak ~10.3 GiB (Strata) vs ~10.5-10.7 GiB (llama.cpp); average board power under load ~210-240 W (Strata) vs ~185-210 W (llama.cpp); memory clock 5,508 MHz throughout. Strata keeps ~90% of the experts each token needs in a GPU-side cache (its logs report 82-94% hit rates), so little crosses PCIe. Caveat: the benchmark prompts are repetitive text, which suits Strata's expert cache and lookup drafting; its cold first runs (47-54 tok/s) were still 30-45% ahead. int8 vs q4_0 KV made no speed difference. The replay test above is the less flattering, real-work number: 1.9x end to end.

Strata build: v0.2.28 (e654c31) from source for sm_61 (`-DSTRATA_ENABLE_CUDA=ON -DSTRATA_NATIVE_EXPERTS=ON -DSTRATA_EXPERIMENTAL_SM60=ON -DCMAKE_CUDA_ARCHITECTURES=61 -DSTRATA_GEOMETRY=q4_lite`, CUDA 12.9, gcc-14), no system packages, setup.sh not used. Model prep from our existing file, no re-quantizing: `qwen4_split_gguf.py`, `iq_pack.py --compat-bf16`, `make_profile.py --no-base --n-layer 40 --n-expert 256`, `mtp_qwen4_rt.py` on the MTP sidecar.

## Failures
- None for Strata: all 127 requests served, no errors in the log other than the benign `could not check for engines left by an earlier run: PermissionError` at startup (the launcher drops privileges and cannot enumerate other users' processes).
- Strata iphone s1 hit max_steps (looping); llama.cpp mtppath s1 and iphone s2 hit max_steps. These are model behaviour in a replay environment that does not answer unrecorded commands, not engine faults.
- Setup mishaps (mine, no effect on results): first llama.cpp attempts OOM'd at `--n-cpu-moe` 30/32/33 with MTP at 131072; the first Strata start failed because I launched it from the wrong working directory (`No module named serve`) and was restarted; the network poller therefore also covers that failed start. No stray servers: every server was stopped by exact process name and verified gone (`stopsrv.sh` prints `clean`, port 8099 free) before the next start and at the end.

## Network check (Strata cell, required)
Method: `strace` is not installed on the bench, so a poller ran `sudo ss -H -tunap` (all TCP and UDP sockets, all states, with owning process) every 0.5 s for the whole Strata cell including the failed first start and the 3 minutes of model load (2,085 polls, log `private/logs/netpoll_strata.log`). Strata itself ran with `--offline` ("no image URL fetch or MCP/tool subprocess").
Result: **no non-loopback connection from any Strata process** (python server, `strata-host`, launcher). Strata's only sockets were 127.0.0.1:8099 (listen) and its loopback clients. Every non-loopback socket seen belonged to something else: sshd (my own ssh sessions and the tunnel from cha0tikhome), NetworkManager (a connectivity check to 195.135.223.50:80, openSUSE's check server, and DHCP to the LAN router), and zypp (`Zypp-main`, background package-metadata refresh to 195.135.223.226:80). Addresses seen, complete list: the ssh peer and DHCP server on the LAN, plus 195.135.223.50:80 and 195.135.223.226:80 (NM and zypp, both openSUSE infrastructure).
Limits: polling at 0.5 s can miss a connect that opens and closes within half a second (the process-level `strace -e trace=connect` would not); the poller also cannot see raw/unix sockets or DNS via a stub resolver beyond what `ss` lists. Treat it as "no sustained or repeated outbound connection," not a proof of none.

## Verdict
Strata keeps this model's agent quality on this test (9.72 vs 9.61 llama.cpp, vs 10.06 for the P14 anchor, all inside the noise of a 2-seed, one-judge-per-scenario test) and is about 1.9x faster end to end (15.4 vs 28.7 min for the same 18 runs) with ~1.8x the decode rate, on the same 11 GB card and the same weights. The one soft spot is the uma scenario, worth more seeds. The network check came back clean at the polling resolution above. Caveats that cost nothing to remember: sampling defaults differ between the two engines, Strata caps thinking at 6144 tokens, and this was one pass.

## Files
- This README. Kept locally, not published: `raw/` (bench-llama-quality.jsonl, bench-strata-quality.jsonl, console logs, the copied P14 12-04 quality.jsonl), `logs/` (llama and Strata server logs, `cfg-qual_strata.json`, `netpoll_strata.log`, dmesg), `judge/` (9 blind packets, instructions, 9 score files), `KEY.json`, `aggregate.txt`, `scripts/` (startsrv.sh, stopsrv.sh, netpoll.sh, netsum.py, runcell.sh, build-packets.py, aggregate.py), `h/` (harness copy, scenarios, soul).
