# Inference Research — Boundary Labs

**Local inference research on consumer hardware — verdicts, replication
guides, and the raw run logs (215+ benchmark runs at first publication, 1,100+ countable
now — see [COUNT.md](COUNT.md)) behind every claim.**

This repo is the receipts: each research program's verdict document plus the raw
TSVs, JSONs, and logs it was derived from. The narrative version — an interactive
timeline of the 30+ milestone experiments — lives at
**[localfamo.us](https://localfamo.us)**, and live production numbers are on
**[dinovitale.com/benchmarks](https://dinovitale.com/benchmarks.html)**.

## The short version

One person, a handful of consumer machines. The first five eras ran from 10.4 tok/s on a
mini-PC CPU to a 35B model in a production trial at ~101 tok/s on two consumer GPUs. That
tower was retired in July 2026; the work since is about the floor rather than the peak —
a laptop iGPU, a 2018 laptop CPU, and a $400 used PC with a GTX 1080 Ti:

| Era | tok/s | What happened |
|---|---|---|
| **CPU** | 10.4 | Beelink mini-PC, i5-1235U, Gemma-4 26B, chronic swap thrashing |
| **Tower** | 32 → 107 | RTX 5060 Ti ×1 then ×2 — GPU offload, SWA discovery, the PCIe ceiling |
| **Genesis** | 22 → 88 | GDN architecture wall in llama.cpp; Genesis-patched vLLM + MTP n=3 broke it open |
| **Nemotron** | 117.6 | Mamba/SSM hybrid MoE — new hardware peak on llama.cpp |
| **Ornith** | ~130 | 35B GGUF beats DeepSeek V3.2 on sequential tool composition (loses overall by 1 pt); NVFP4 production trial at 131K ctx |
| **Laptop iGPU** (2026-10 →) | 33–37 | ThinkPad P14s, Radeon 860M, Vulkan: Qwen3.6-35B-A3B + MTP; ROCm vs Vulkan; model surveys; Qwen4-35B-A3B scores higher and runs slower (23) |
| **GTX 1080 Ti** (2026-12) | 5 → 51 | Used $400 PC on the open-source nvdriver kernel driver: 7B goes 5.1 → 51.5 tok/s once the memory clock is raised; Qwen4-35B-A3B at 36–39, 21 with 119k tokens in context; two cards and the Chinook engine, with 36 LocalMaxxing runs, up to 96 tok/s; a 476B DeepSeek V4.1 Flash at 7-8 tok/s with 64 GB of RAM |

**The tower era ended 2026-07-20** (machine retired, GPUs sold — see [HARDWARE.md](HARDWARE.md)). Its last production stack was Genesis — Qwen3.6-27B INT4 on vLLM — restored as default 2026-07-03 after the Ornith trial (2026-06-26 → 2026-07-03), ~97 tok/s warm, [verified 2026-07-08](tower/genesis/warm-20260708.json). Everything under [`tower/`](tower/) is a dated record of a machine that no longer exists; the numbers stand, the "production" language in those documents is historical.

## Start here

- **[RESULTS.md](RESULTS.md)** — every research program, its headline number, and a link to the verdict
- **[HARDWARE.md](HARDWARE.md)** — the exact rigs, so "consumer hardware" is a checkable claim
- **[tower/genesis/](tower/genesis/)** — full replication guide for the tower's last production stack (flags, install, ops)
- **[BENCHMARK-PROTOCOL.md](BENCHMARK-PROTOCOL.md)** — how measurements are taken here: boost vs sustained clocks,
  order effects, single-variable discipline, what every published figure must carry. Each rule is there because
  breaking it produced a number we had to retract
- **[tower/experiment-mode.md](tower/experiment-mode.md)** — tower-era operational lockout (freeing the GPUs for a run)
- **[trust-matters-part2/](trust-matters-part2/)** — receipts for the *Trust Matters Part II* §6.2 three-arm control, rerun 2026-10-27
  with full retention after the v1 table's SOUL total was caught mis-summed (corrected in v2, [10.5281/zenodo.23689166](https://doi.org/10.5281/zenodo.23689166))
- **[papers/](papers/)** — *Commodity Hardware for Persistent AI Companions* and
  *What the Score Measured: Failure Attribution in an Agent Memory Evaluation*
  (Vitale & Guo, Zenodo preprint, [10.5281/zenodo.22980060](https://doi.org/10.5281/zenodo.22980060))
- **[p14-krackan/](p14-krackan/)** — ROCm vs Vulkan on an AMD Krackan Point iGPU: the compiler beats the
  backend, and ROCm loses on power, not compute. Then a [7-model MoE survey](p14-krackan/2026-10-20/) on the
  same box: the incumbent holds, and the fastest model was the worst agent
- **[p14-krackan/2026-12-04-qwen4/](p14-krackan/2026-12-04-qwen4/)** — Qwen4-35B-A3B vs Qwen3.6-35B-A3B on the same iGPU: Qwen4
  scores about two points higher out of 11 on the blind-judged agent replay (scores published, transcripts held back) and is about a third slower
  at short context; MTP drafting helps it far less
- **[gtx1080ti-nvdriver/](gtx1080ti-nvdriver/)** — a 2017 GTX 1080 Ti on the open-source nvdriver kernel driver:
  what the memory clock does to token generation, a same-evening comparison against NVIDIA's own driver,
  Qwen4-35B-A3B on 11 GB out to a 119k-token context, power, temperature, and the runs that hung
  — plus [two cards, Chinook and 36 LocalMaxxing Verified runs](gtx1080ti-nvdriver/chinook-localmaxxing-20261210/) (2026-12-10)
  and, 2026-12-11 to 12-15, [DeepSeek V4.1 Flash 476B on two cards](gtx1080ti-nvdriver/deepseek-v41-flash-20261214/) (with two corrections to
  numbers we posted), the [48 -> 64 GB RAM upgrade that corrupted data at XMP 3200](gtx1080ti-nvdriver/ram-64gb-20261215/),
  and driver work toward running the 1080 Ti on NVIDIA's own firmware only ([driver notes](gtx1080ti-nvdriver/driver-notes-20261215/))
- **[p14-krackan/2026-12-10-strata-gfx1152/](p14-krackan/2026-12-10-strata-gfx1152/)** — Strata on the Radeon 860M (gfx1152): it does not build as shipped, a two-line patch fixes that,
  and llama.cpp on Vulkan is still ahead on that laptop (report only)
- **[longmemeval/](longmemeval/)** — does agent memory survive a model change? Harness, three-reader run,
  instrumented rerun, four-rater blind judging. Written up in [*What the Score Measured*](https://doi.org/10.5281/zenodo.22980060);
  rubric, test matrix and judging protocol in Guo's [companion report](https://doi.org/10.5281/zenodo.23273896)

## How to read the receipts

Each program directory (under [`tower/`](tower/) for the tower era, at the top level
for everything since) contains the experiment driver or scripts, the raw outputs
(TSV / JSON / logs), and a verdict document. The verdicts
make claims; the raw files are the evidence. Nothing is cherry-picked — failed runs
and dead ends are committed alongside the wins, because the failures are usually
where the useful information is.

What is and is not scrubbed: endpoint addresses in the tower-era logs are replaced with
placeholder names (`tower`, `home-server`, `tailscale-host`), and MAC addresses and network names in
the agent-replay fixtures are placeholders. Machine hostnames (`cha0tiktower`,
`cha0tikp14`, `cha0tikbench`, …) and home-directory paths are left as they were. The
numbers are untouched.

## Who

[Dino Vitale](https://dinovitale.com) — Boundary Labs.
Writing at [dinovitale.com](https://dinovitale.com), longer essays on
[Substack](https://dinovitale.substack.com).
