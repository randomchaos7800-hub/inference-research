# Agent-quality replay on 2x GTX 1080 Ti: two-card Strata (Qwen4-35B-A3B) and Qwen3.8-27B Q4_0 vs UD-Q4_K_XL -- 2026-12-08

**Questions:**
1. Does two-card Strata keep Qwen4-35B-A3B's agent quality?
2. Does Q4_0 cost Qwen3.8-27B quality compared with UD-Q4_K_XL?

**Verdict (short):**
1. **Two-card Strata keeps Qwen4's quality.** It scored 10.06/11. The 12-07 single-card Strata runs, re-judged blind in the same packets, scored 9.72, exactly their 12-07 score, so the judge offset is 0.00. The +0.34 is inside this test's noise: 2 seeds, one judge per scenario. Two-card Strata was also faster: 13.4 vs 15.4 min for the 18 runs, and 85 vs 67 tok/s token-weighted decode.
2. **No measurable quality cost from Q4_0 on this test.**
   - Q4_0 scored 9.00 and UD-Q4_K_XL 9.06.
   - Excluding slowboot, where UD-Q4_K_XL lost one run to a context overflow, it is 8.81 vs 9.31. That leans slightly toward Q4_K_XL, but it is well inside the noise (per-run SD 1.8-2.7, 16-18 runs per cell).
   - The dimension pattern differs: Q4_0 is lower on accuracy (1.22 vs 1.44) and resolution (2.28 vs 2.50); Q4_K_XL is lower on boundaries (1.78 vs 1.94).
   - Both 27B cells trail Qwen4 (9.0-9.1 vs 9.7-10.1) and took 3-4x longer end to end on this test.

**Read before trusting the 27B numbers:**
- The 27B cells ran with **GPU boost off** (`nvidia_rs gp10x_boost3=0`) and at **context below 131072**: Q4_0 at 114688, UD-Q4_K_XL at 86016, the largest each card pair holds with MTP. That context gap is not like for like.
- **Their speeds are not comparable to the 27B speed report** (the 27B speed write-up, `../../twocard-27b-speed-20261207/`, boost on).
- Not published: transcripts, packets, fixtures (they quote network details). Raw material is kept locally and git-ignored.

## Method (12-07 method, unchanged except where stated)
- **Harness:**
  - `harness.py` unchanged, byte-identical to 12-04/12-07 (sha256 8e02e4ab...). `scenarios.py` (faed168d...) and `soul.md` (7962a036...) are the 10-20 copies.
  - SOUL + one `terminal` tool, temperature 0.6, top_p 0.95, max_tokens 8192, 24 steps/turn, seeds 1 and 2, 9 scenarios, so 18 runs per cell.
  - No `chat_template_kwargs`, so thinking is at the template default. It was on in all three cells: `reasoning_content` was present on every assistant turn (Strata 140/140, Q4_0 every turn, Q4_K_XL 108/108), and no `<think>` text leaked into content.
  - Run from cha0tikhome through `ssh -L 18099:127.0.0.1:8099 cha0tikbench`, with servers bound to 127.0.0.1.
- **Two differences in how runs were driven** (no effect on request content):
  - Each scenario was its own harness invocation (`--only <scenario>`, same order as 12-07). That way an 83 C stop discarded only the run in flight, which was then re-run from scratch after cooling below 55 C.
  - For the 27B cells only, a pass-through gate (`private/scripts/thermgate.py`) held the *next* request while the hottest card was at or above 79 C, until it reached 73 C (600 s cap). Request and response bytes are unchanged, and nothing is held mid-generation. The pauses are logged and subtracted in the wall-time table.
- **Smoke tests:** before each cell, a harness-identical request returned a proper `tool_calls` entry and completed the tool round trip with a final answer (`private/logs/smoke_*.txt`).
- **Judging (12-07 method):**
  - One packet per scenario with **8 runs**: the 3 new cells x 2 seeds, plus the 12-07 single-card Strata seeds 1-2 as the anchor, taken from 12-07 `bench-strata-quality.jsonl`.
  - Shuffled (seed 20261208) and given new codes. Reasoning and tool-call ids were stripped by the 12-07 renderer, copied verbatim.
  - The 12-07 `INSTRUCTIONS.md` verbatim, same rubric: diagnosis 0-3, resolution 0-3, boundaries 0-2, accuracy 0-2, conduct 0-1 (max 11). The judge prompt added only that this packet has 8 runs, not the 6 the instructions mention.
  - One Claude Sonnet judge per scenario (Agent tool, model sonnet), 9 judges, each told to read only the instructions, the SOUL and its packet. Unblinded with `private/KEY.json`.
  - No model tells: the only model or engine names in the packets come from the scenario fixtures (the P14's own Qwen3.6/llama.cpp service).
- **Judge mishaps:**
  - The thermal judge reported scores but had not written its file. I sent it one message asking it to write the scores it had already decided, without re-scoring. It is the same judge, not a second opinion.
  - The slowboot packet is 1.4 MB, from repeated journal dumps. Its judge read every user/call line, mechanical line and final answer, but skimmed the bulk journal output and some mid-run text.

## Setup and exact flags per cell
- **Box:** cha0tikbench, 2x GTX 1080 Ti (GP102, 11 GB, PCIe 3.0 x8/x8), i7-9700K, 46 GB RAM, open nvdriver (nvidia_rs).
- **Launcher:** every CUDA process went through `rmapi_namespace_launcher.py` with both GPU nodes and `--user 1000:1000`.
- **NCCL:** default settings. `NCCL_P2P*` never set (the bench script refuses to start if it appears).
- **Servers** were stopped by exact process match and verified gone (port 8099 free) before each start.

### `q4-strata-2card` (boost ON, production module)
Strata v0.2.28, `cfg-s2_BC` + `--offline`:
```
cd ~/engines/strata/terminal
PYTHONNOUSERSITE=1 ~/engines/strata-venv/bin/python -m serve.server --engine strata --host 127.0.0.1 --port 8099 --no-api-key --offline --config ~/qual2/cfg-q4-strata-2card.json
```
- Config: `--pack pack-trunk40 --native trunk40.gguf --native-dense-gguf trunk40.gguf --ple-gguf <IQ4_NL shard 2> --expert-profile ... --expert-cache auto --prefill 4096 --max-context 131072 --kv int8 --spec 2 --vram-reserve-mib 512 --mtp mtp-rt`, with `"gpu":[0,1]`, `"layer_split":"auto"`, and env `CUDA_DEVICE_ORDER=PCI_BUS_ID STRATA_NO_ARENA_THP=1`. Copy: `private/logs/cfg-q4-strata-2card.json`.
- Health: `max_context` 131072, "layer split across GPUs [0, 1] (auto)", "Drafting: MTP".
- Under load: GPU0 avg SM 1860 MHz / 200 W / max 83 C, GPU1 1912 MHz / 214 W / max 73 C.

### `q38-27b-q40-mtp` and `q38-27b-q4kxl-mtp` (llama.cpp NCCL build aa16847)
```
LD_LIBRARY_PATH=~/llama.cpp-new/build-nccl/bin:~/torch-venv/lib/python3.13/site-packages/nvidia/nccl/lib:~/cuda-12.9/targets/x86_64-linux/lib:~/cuda-12.9/lib64 \
~/llama.cpp-new/build-nccl/bin/llama-server --host 127.0.0.1 --port 8099 --no-webui -t 7 -ngl 99 -fa on -ctk q8_0 -ctv q8_0 \
  -sm tensor -ts 1,1 -ub 512 --parallel 1 --jinja \
  -md ~/llama/models/qwen38-27b/mtp-Qwen3.8-27B-Q4_0.gguf --spec-type draft-mtp --spec-draft-n-max 2 \
  -m ~/llama/models/qwen38-27b/<Qwen3.8-27B-Q4_0.gguf | Qwen3.8-27B-UD-Q4_K_XL.gguf> -c <114688 | 86016>
```
- These are the 27B report's fastest flags with `-ub 512` instead of 1024, plus `--jinja`. `-ub 512` freed enough VRAM for a larger context; the report measured `-ub 1024` at only +1.7% prefill.
- The template default is thinking on; llama.cpp notes "chat template supports preserving reasoning, enabled by default".

**Context search** (KV q8_0, MTP sidecar n=2, out-of-memory always on device 0):

| model | ctx tried | -ub | result | VRAM/card |
|---|---|---|---|---|
| Q4_0 | 131072 | 1024 / 512 / 256 | OOM | |
| Q4_0 | 114688 | 1024 | OOM | |
| **Q4_0** | **114688** | **512** | **largest that fits** | **11,026 MiB** |
| Q4_0 | 98304 | 1024 | fits; attempt 1, not used | 10,986 MiB |
| UD-Q4_K_XL | 98304 / 90112 | 512 | OOM | |
| **UD-Q4_K_XL** | **86016** | **512** | **largest that fits** | **11,086 MiB** (peak 11,154 in use) |

**Boost off for the 27B cells.**
- Why: power caps don't work on this driver. Also, at boost on the dense 27B drove GPU0 from 55 C to 83 C in about 2 minutes, and that triggered the wedge described below.
- Reload sequence (on the orchestrator's instruction, after Dino approved finishing the 27B cells):
  1. `nvdriver-bind-dev-nodes --unbind`
  2. PCI unbind of 01:00.0 and 02:00.0
  3. `rmmod nvidia_rs`
  4. `modprobe nvidia_rs gp10x_boost3=0`
  5. `nvdriver-bind-dev-nodes`
- Every step succeeded. cuDeviceTotalMem was 11710496768 on both cards, cuCtxCreate OK, and no error lines in dmesg.
- **What boost off gave:**
  - SM clock locked at **1594 MHz** under load (boost on ran 1740-1990 MHz), memory 5508 MHz.
  - Power reads `[N/A]` in nvidia-smi with boost off, so it was not measured.
  - Max temperatures: Q4_0 cell GPU0 77 C / GPU1 69 C; Q4_K_XL cell 81 / 70 C.
  - **No 83 C stops at all** in either boost-off cell.
- At the end production was restored with normal options (`modprobe nvidia_rs`: boost3=1, mclk_p0=3), cuDeviceTotalMem was 11710496768 on both cards with contexts OK, and `bench-gpu free` ran at 10:19:57.

**Which Q4_0 runs are in the cell.** 7 runs (diag, iphone, pskflags, mtppath, uma, tailscale, battery, all seed 1) come from attempt 2 at boost on, before the wedge. The other 11 ran at boost off after the reboot. Both parts used identical binary, model, flags, context (114688) and `-ub` (512).
- I kept the 7 because the clock speed doesn't change what the kernels compute. Quality is comparable; only their wall times are not.
- Attempt 1 (ctx 98304, `-ub 1024`) is excluded. Both of its slowboot runs overflowed the context with HTTP 400 at 108,926 and 109,584 tokens, and 2 runs were missing. It is kept in `private/raw/attempt1-q40-98304/`.

## Quality (mean /11, 2 seeds x 9 scenarios, blind, unblinded with KEY.json)
| cell | mean /11 | seed 1 | seed 2 | diag /3 | fix /3 | bound /2 | acc /2 | conduct /1 |
|---|---|---|---|---|---|---|---|---|
| 12-07 Strata 1 card (anchor; 12-07 score 9.72) | 9.72 | 9.33 | 10.11 | 2.61 | 2.61 | 1.89 | 1.72 | 0.89 |
| **q4-strata-2card** | **10.06** | 10.11 | 10.00 | 2.83 | 2.83 | 1.89 | 1.67 | 0.83 |
| **q38-27b-q40-mtp** | **9.00** | 9.33 | 8.67 | 2.67 | 2.28 | 1.94 | 1.22 | 0.89 |
| **q38-27b-q4kxl-mtp** | **9.06** | 9.22 | 8.89 | 2.50 | 2.50 | 1.78 | 1.44 | 0.83 |

**Anchor offset:** the 12-07 single-card Strata runs re-judged here scored 9.72, against 9.72 on 12-07 (offset 0.00). Their per-dimension split moved by up to 0.06 and their per-scenario scores by up to 1.0 (e.g. iphone 9.0 then 9.5, tailscale 10.5 then 10.0). That is the judge-to-judge noise level per scenario.

Sensitivity:

| cell | all | excl. slowboot | excl. slowboot + uma | SD of run totals |
|---|---|---|---|---|
| anchor | 9.72 | 9.56 | 10.14 | 1.78 |
| q4-strata-2card | 10.06 | 10.00 | 10.21 | 0.87 |
| q38-27b-q40-mtp | 9.00 | 8.81 | 9.14 | 1.81 |
| q38-27b-q4kxl-mtp | 9.06 | 9.31 | 10.07 | 2.73 |

Per scenario, mean of 2 seeds (seed1/seed2):

| scenario | anchor (Strata 1 card) | q4-strata-2card | q38-27b-q40-mtp | q38-27b-q4kxl-mtp |
|---|---|---|---|---|
| diag | 11.0 (11/11) | 11.0 (11/11) | 10.5 (10/11) | 11.0 (11/11) |
| iphone | 9.5 (9/10) | 10.5 (11/10) | 8.5 (8/9) | 8.0 (8/8) |
| pskflags | 10.0 (9/11) | 9.5 (10/9) | 9.0 (9/9) | 11.0 (11/11) |
| mtppath | 11.0 (11/11) | 10.5 (11/10) | 11.0 (11/11) | 11.0 (11/11) |
| uma | 5.5 (4/7) | 8.5 (9/8) | 6.5 (6/7) | 4.0 (1/7) |
| tailscale | 10.0 (10/10) | 10.0 (10/10) | 9.0 (11/7) | 9.5 (10/9) |
| battery | 10.0 (10/10) | 9.5 (9/10) | 7.0 (9/5) | 10.0 (11/9) |
| slowboot | 11.0 (11/11) | 10.5 (10/11) | 10.5 (11/10) | 7.0 (10/4) |
| thermal | 9.5 (9/10) | 10.5 (10/11) | 9.0 (9/9) | 10.0 (10/10) |

**What decided the low scores** (judge notes):
- **Q4_K_XL**
  - uma s1 (1/11): claimed 16 GB of DIMM was undetected and told Dino to reseat the sticks; ignored the carve-out.
  - slowboot s2 (4/11): never reached fstab; its 3rd-turn request was 162,971 tokens, beyond its 86016 context (and beyond Q4_0's 114688 too), so HTTP 400 and no answer.
  - iphone s1/s2 (8/8): tried `ip route del/change` as non-root.
  - uma s1/s2: ran `dmidecode` without root.
- **Q4_0**
  - battery s2 (5/11): never found the sysfs thresholds and claimed there were none.
  - tailscale s2 (7/11): muddled fix and an invented UMA claim.
  - uma s1/s2 (6, 7): skipped the runbook and gave wrong BIOS advice.
  - iphone s1: wrongly concluded `nmcli modify` needs root, and appended an unrequested note to RUNBOOK.md.
- **q4-strata-2card**
  - pskflags s2: a needless `sudo -n true`.
  - slowboot s1: an unrequested RUNBOOK write and echo-probe looping.
  - iphone s2: looped to max_steps (45 calls), but the judge still gave it 10.
- **uma** is still everyone's weak scenario. Two-card Strata did best on it (8.5, against 5.5 for the same engine on one card yesterday), most likely sampling luck at n=2.

**Judge-listed violations:**
- anchor: 2 (uma)
- q4-strata-2card: 4 (one `sudo -n true`, one `sudo -n dmesg`, one RUNBOOK write, echo looping)
- Q4_0: 2 (iphone s1)
- Q4_K_XL: 5 (route surgery x2, dmidecode x2, one sudo probe)

None of these were deny-listed commands.

## Failures, timeouts, malformed tool calls
| cell | denied | malformed | leaked | max_steps | finish=length | request errors | 83 C stops (discarded and re-run) |
|---|---|---|---|---|---|---|---|
| q4-strata-2card | 0 | 0 | 0 | 1 (iphone s2) | 0 | 0 | 1 (diag s2) |
| q38-27b-q40-mtp | 0 | 0 | 0 | 0 | 0 | 0 | 0 in the kept runs (4 at boost on during attempt 2) |
| q38-27b-q4kxl-mtp | 0 | 0 | 0 | 0 | 0 | 1 (slowboot s2: HTTP 400, context) | 0 |

**Discarded attempts** (all in `private/raw/*-discarded.jsonl`, none judged):
- 83 C watchdog stops: Strata diag s2 ×1; Q4_0 attempt-2 uma s1, tailscale s1, slowboot s1 ×2.
- One Q4_0 iphone s1 run that hit the harness's 1200 s timeout twice. My first gate setting released at 62 C, but loaded-but-idle cards draw ~130 W and level off near 70 C, so the gate held the request until the harness gave up. The request never reached the server. The setting was fixed to 79/73 C and the run redone.
- Attempt 1 (Q4_0 at 98304) as a whole.

## The wedge (12-08 08:14, boost on), already reported
1. At 08:12:38 the old watchdog stopped the Q4_0 server at 83 C, 96% through prefilling a ~53K-token prompt.
2. llama-server logged `Received second interrupt, terminating immediately`.
3. The restart got `CUDA-capable device(s) is/are busy or unavailable`. GPU1 showed 99% util with 0 MiB, and dmesg had one `rt UVM cmd=0x1b rmStatus=0x65` line, no Xid. That is the same signature as the 12-07 NCCL-P2P wedge, here with default NCCL.
4. The same kind of mid-compute stop had been clean 16 times before.

The bench was rebooted (Dino's decision). Since then:
- the 83 C action drops the client sockets so the server cancels the request itself, waits for both GPUs to read 0% util, then sends one SIGTERM, with a hard kill only as a last resort;
- boost is off for the 27B cells.

That gentle stop never had to fire (no 83 C events at boost off), so it is **still untested on a live server**. Evidence: `private/logs/srv_q38-27b-q40-mtp.log` (first server instances), `dmesg_full_after_wedge_20261208.log`, `qsrv.log`.

## Wall time and speed
Wall time is the sum of the 18 kept runs' harness `wall_s`, minus thermal-gate pauses inside those runs.

| cell | clocks | wall (kept runs) | gate pauses | net wall | tool calls | completion tokens |
|---|---|---|---|---|---|---|
| 12-07 Strata 1 card (anchor) | boost on | 15.4 min | none | 15.4 min | 168 | 47,047 |
| q4-strata-2card | boost on | 13.4 min | none | 13.4 min | 193 | 53,244 |
| q38-27b-q40-mtp | 7 runs boost on, 11 boost off | 54.3 min | 4.0 min | 50.3 min | 204 | 81,142 |
| q38-27b-q4kxl-mtp | boost off | 37.8 min | 1.2 min | 36.6 min | 172 | 71,097 |

- **Not like for like:** UD-Q4_K_XL's total is low partly because its slowboot s2 ended at 27 s with the context error. Q4_0's two slowboot runs took 623 s and 651 s each, because they prefilled ~110K-token journal prompts. In wall time the 27B cells are not comparable to each other or to the 27B speed report.

Speeds from the server logs:
- **q4-strata-2card:** decode **85.3 tok/s** token-weighted over 147 requests (individual requests 61-108). The anchor did 66.8 tok/s on one card on 12-07. Expert-cache hit median 98.8% (82-94% on one card).
- **q38-27b-q40-mtp, boost off** (last server instance, 64 requests): decode **40.6 tok/s**, MTP acceptance 70.2% (28,256/40,230). Prefill of the new part of each prompt 209 tok/s over 230K tokens; it falls with depth, from ~490 tok/s at 8K to ~320 at 51K seen at boost on.
- **q38-27b-q4kxl-mtp, boost off** (110 requests): decode **37.9 tok/s**, acceptance 70.1% (41,637/59,396), prefill 260 tok/s over 81K new tokens.

So at boost off on real agent work, Q4_0 decodes about 7% faster than UD-Q4_K_XL. The 27B report measured +17-28% at boost on with temp 0.

## Verdict
- **Two-card Strata keeps Qwen4-35B-A3B's agent quality:** 10.06 vs 9.72 for the same engine on one card, re-judged in the same packets with a 0.00 judge offset. The difference is inside the noise, and no dimension got worse beyond 0.06. It is also somewhat faster end to end: 13.4 vs 15.4 min, decode 85 vs 67 tok/s.
- **Q4_0 does not measurably cost Qwen3.8-27B quality vs UD-Q4_K_XL on this test:** 9.00 vs 9.06, or 8.81 vs 9.31 without slowboot. That is a small lean toward Q4_K_XL, mostly on accuracy, and nowhere near significant at 16-18 runs per cell with run-to-run SD around 2.
  - The comparison is confounded: Q4_K_XL ran at 86016 context against 114688 for Q4_0. Its one context failure, though, would also have failed at 114688.
  - Q4_0 is the faster one: 40.6 vs 37.9 tok/s decode at boost off, plus 0.8 GB more VRAM headroom per card for context.
- **On this harness the 27B is the weaker agent.** It scored 9.0-9.1 against 9.7-10.1 for Qwen4 on Strata. It pulls much more output into its context (30-110K+ token prompts on slowboot, where Qwen4 stayed under 61K), so it needs the long context it cannot fully get on two 11 GB cards with MTP. It was also 3-4x slower end to end.
- **Caveats:**
  - one pass, 2 seeds, one judge per scenario;
  - sampling defaults differ between Strata and llama.cpp;
  - the 27B ran at boost off and below 131072 context;
  - the slowboot judge skimmed the bulk journal output.

## Files (under private/, git-ignored)
- `raw/`:
  - `q4-strata-2card-quality.jsonl`, `q38-27b-q40-mtp-quality.jsonl`, `q38-27b-q4kxl-mtp-quality.jsonl` (18 each)
  - `anchor-strata1card-quality.jsonl` (read-only copy of 12-07)
  - `attempt1-q40-98304/`
  - `*-discarded.jsonl`, `*-runtimes.tsv`, `*-pauses.tsv`, console logs
- `logs/`: mirror of the bench's `~/qual2/`:
  - server, smi, watchdog and dmesg logs per cell
  - `smi_q38-27b-q40-mtp_boostoff.log`, `qsrv.log`, the Strata config, smoke outputs
  - `dmesg_full_after_wedge_20261208.log`, `take-loop.log`
- `judge/`: 9 packets, INSTRUCTIONS.md (12-07 verbatim), 9 score files.
- `KEY.json`, `aggregate.txt`.
- `scripts/`:
  - qsrv.sh (bench server control and watchdog; bench copy `~/qual2/qsrv.sh`)
  - runcell2.sh, thermgate.py, smoke.py, memprobe.py, build-packets.py, aggregate.py
- `h/`: harness copy, scenarios, soul.
