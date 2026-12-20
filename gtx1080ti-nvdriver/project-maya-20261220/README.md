# Project Maya v1.2.33 on 2x GTX 1080 Ti, 2026-12-20

Qwen4 engine by Peasant Smith / Project Maya - https://github.com/mw00/project-maya

Mistral 5 Nano engine by Peasant Smith / Project Maya - https://github.com/mw00/project-maya

The Qwen4 and Mistral 5 Nano engines are under the Project Maya Attribution License 1.0. The rest of the Project Maya tree at this tag is MIT. Model weights keep their own upstream terms (Qwen Apache 2.0 / Qwen Community License; Mistral's NemoChonk license).

## Short answer

Maya v1.2.33 (`dce6cdc8f0edbfd2caaf15b43bb9ac2ab5343f40`) runs on this box (2x EVGA GTX 1080 Ti, nvdriver, CUDA 12.9). On the same two cards it is slower than the Strata Qwen4 server we already run, and it is a plausible second engine for Mistral 5 Nano. DeepSeek V4.1 Flash was not downloaded. A follow-up to mmap the existing pruned-192 GGUF never reached a load: `maya-ds4` does not compile for sm_61. The GPU was not taken.

Maya's own `--bench` (greedy, thinking off, three 256-token answers, cold prompts, two repeats). Our older numbers are different benches on this same machine; they are in the table so the gap is visible, and they are not a paired A/B.

| | Maya v1.2.33, this run | Same 2x 1080 Ti, our earlier receipts |
|---|---|---|
| Qwen4-35B-A3B UD-IQ4_NL decode | **56.8** (56.8–56.9) then **57.0** (57.0–57.0). Drafting off. 128K, q8 KV | Strata live service, 2026-12-18: **median 61.95** (57.9–65.0), MTP on. Cascade note: **65–74**. Two-card Strata MTP, 2026-12-07/08: **84**. llama.cpp two-card: **55–57** |
| Qwen4 prefill | **102** at 2K, **99–100** at 8K | Strata daily: **878.8** at 3,967 tokens. Cascade note: **790–800** |
| Mistral 5 Nano decode | Maya-S IQ2_M, 32K, drafting on, **78% / 79%** of drafts kept: **43.9** (40.1–48.1) then **53.6** (50.5–66.4) | Our Strata hand port, MXFP4, 2 cards: **41.5–41.9** empty, **33.05** at a cold 32K. Official Strata 0.2.35: **15.25** default, **28.40** with `--cpu-experts 7`, **one card** (two-card start exits 6). llama.cpp MXFP4: **22.9** |
| Mistral 5 Nano prefill | **155–163** at 2K, **152–157** at 8K | Hand port **227** near 3K, **234** at 32K. Official Strata **68–73**. llama.cpp **259** at 3K |

Qwen4 in Maya turned drafting off by itself, on both repeats: `drafting changed a greedy answer in the measurement (a backend whose rows depend on the batch)`. The MTP file was loaded. The 57 tok/s figure is without speculative decoding. Prefill is the large gap versus Strata (about 100 tok/s versus about 800–880).

NemoChonk in Maya did use both cards, and drafting stayed on. The warm repeat's median (53.6) is above our hand port's empty-context 41.5, on a smaller pack: Maya publishes Maya-S as IQ2_M with KL 0.0444 versus their Maya-L. Our 41.5 is AtomicChat MXFP4. The spread inside a repeat is the drafter (one answer in the second repeat accepted 152 of 165 drafts and ran at 66.4; another accepted 81 of 121 and ran at 50.5). Quality was not measured.

Pascal is still "experimental, not validated yet" in Maya's own README. This run is a data point on sm_61, outside the V100-and-newer set their Mistral table lists.

## Network audit

Safe to run here, with the off switch set.

Checked on the pinned tree before the GPU window, and again against `serve/update.py`, `serve/telemetry.py`, `serve/server.py`, and `maya.py` while writing this note.

- `serve/telemetry.py` reads local hardware (NVML or sysfs, psutil, hwmon). It does not send those readings out.
- The one release check is `GET https://api.github.com/repos/<origin>/releases/latest` in `serve/update.py`. It runs when the dashboard asks, at most every six hours. `MAYA_UPDATE_CHECK=0` disables it (the code defaults to on). `run-trial.sh` set `MAYA_UPDATE_CHECK=0` and `HF_HUB_DISABLE_TELEMETRY=1` on every Maya process. The dashboard was not opened.
- Hugging Face and other file downloads happen during explicit setup. This trial downloaded the NemoChonk Maya-S GGUF and the Qwen4 MTP file that way. The Qwen4 UD-IQ4_NL weights were symlinks to the copies already on the box.
- `serve/server.py` fetches an image only when a request carries an `http://` or `https://` image URL. Vision was off (`--no-vision`). No such request was sent.
- `serve/mcp.py` talks only to an MCP URL the operator configures. None was configured.
- No Sentry, PostHog, Segment, or Amplitude client in `serve/`, `maya.py`, `tools/`, or `src/`.

## What failed, and what was skipped

- **DeepSeek V4.1 Flash was skipped on the first pass.** In `docs/MEMORY.md` at this tag, the smallest pack for both the 1017 and the 1214 is Maya-XS: **121 GB** resident, **128 GB** recommended, download **277 GB** (1017) or **283 GB** (1214). This box has 22 GB of VRAM and 62 GB of RAM, and the trial cap was about 200 GB of new disk. A 46 GB GPU pool does not change the 121 GB resident number. The follow-up below tried the GGUF already on disk, and the engine did not build.
- **Qwen4 drafting disabled itself** on both benches, so this receipt has no Maya MTP decode number for Qwen4.
- **No per-PC Qwen calibration was stored.** Setup said: `calibration: nothing measured for this PC and build yet: the engine's defaults`. The bench's own drafting measurement is what turned drafting off.
- **Nemo context stayed at 32K**, the setup's recommended choice. The menu goes to 1M. We did not run a needle or a quality set on either model.
- **nvidia-smi memory used read 0–2 MiB** on every sample. That is the usual nvdriver gap. Placement below is from the engine log.
- Setup printed two non-fatal lines and still exited 0: a planned note that `mknod`/`chmod` failed while making a staged `/dev` read-only, and a pip warning that `/root/.cache/pip` is not writable. Both engine builds finished (Qwen 68 files in 3:59, Nemo 24 files in 1:08, `sm_61`, CUDA 12.9, g++-14).
- **No Xid, no wedge, no reboot.** `dmesg` before the take and after the free contain zero `Xid` lines and zero `NVRM` lines. `xid-before.txt` and `xid-new.txt` are empty.

## Versions and placement

| | |
|---|---|
| Maya | tag `v1.2.33`, commit `dce6cdc8f0edbfd2caaf15b43bb9ac2ab5343f40` (annotated tag object `795ebbffaa6078bd3d813bbe40900ebb774462dd`), `VERSION` file `1.2.33` |
| Engine | `maya-qwen4moe` `0.1.0-dev+v1.2.33`, `spec_ref=c1ba741d`; `maya-nemochonk` from the same tree. Vendored llama.cpp reported by setup: `3cf03257f2` |
| CUDA | 12.9.86 (`cuda_12.9.r12.9/compiler.36037853_0`), g++-14 14.4.0, built for `sm_61` |
| Box | cha0tikbench, kernel 7.3.6-2-default, i7-9700K, 62 GB RAM, 2x GTX 1080 Ti, PCIe 3.0 x8/x8, `nvidia_rs` (nvdriver) with 580.178.04 userspace |
| Install | `~/maya` on the bench only (906 MB). Models under `~/models/maya` (38 GB). Production `~/engines/strata*`, `llama-qwen4.service`, and `~/nvdriver` were not modified |
| Disk after | 283 GB free on `/` |

Qwen4, both repeats, context 131072, q8 KV, weights mapped 32.68 GiB, ready in 59 s then 49 s:

- GPU0 `0000:01:00.0`: layers 0–20, 9765 MiB; backend 10434 MiB; 701 MiB of KV pages in RAM
- GPU1 `0000:02:00.0`: layers 21–39 plus the head, 9869 MiB; backend 10430 MiB; 701 MiB of KV pages in RAM
- Routed experts: 10185 in VRAM, 55 in RAM (98 MiB)

NemoChonk Maya-S, context 32768, KV auto (0.35 GiB at full context), ready in 104 s then 14 s:

- Layer split reported as GPU0 18 layers / 16.0 GiB, GPU1 22 layers / 18.2 GiB, plus the built-in MTP block
- Experts: 6188 in VRAM, 8148 in RAM (8 CPU threads). The GiB figures are the engine's split accounting; the expert line is what did not fit in the 11 GB cards

## sha256

Computed on the bench with `sha256sum`. Each one matches the pin in Maya v1.2.33 (`tools/qwen4/download.json`, `tools/nemochonk/download.json`).

| File | Bytes | sha256 |
|---|---:|---|
| `Qwen4-35B-A3B-UD-IQ4_NL-00001-of-00002.gguf` | 21,581,766,752 | `0a424f33976fab7bd827b2234482eb53e1b330bda3fc8a9c2d0fdb0c8c67c71b` |
| `Qwen4-35B-A3B-UD-IQ4_NL-00002-of-00002.gguf` | 11,520,258,240 | `419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4` |
| `mtp-Qwen4-35B-A3B-20261207-Q8_0.gguf` | 2,006,805,984 | `09ee7bbed8eb6e8108c4d5eadbfb34f24e899a74ebae65a6675e7b0d660d7cf6` |
| `NemoChonk-Nano-95B-A7B-Preview-Maya-S-IQ2_M.gguf` | 38,628,042,176 | `72fc45471a23d6ff9d7304a3f76f75dcf0daf467035b008d39fb2adc474fdd86` |

The two Qwen4 UD-IQ4_NL shards are symlinks to `~/llama/models/qwen4/UD-IQ4_NL/`. They were not downloaded again. The second shard's hash is the shared n-gram file Maya lists for this quant.

## Temperatures and Xid

hwmon sampled from the take until the free (120 snapshots). `hwmon2` is `nvdriver` on `0000:01:00.0`, `hwmon3` is `nvdriver` on `0000:02:00.0`.

| Sensor | Min | Max | Max at |
|---|---:|---:|---|
| GPU0 edge | 32°C | **69°C** | 2026-12-20T09:53:38-08:00 (Qwen bench 1) |
| GPU1 edge | 33°C | **65°C** | 2026-12-20T09:54:08-08:00 |
| CPU package | 17°C | 51°C | 2026-12-20T09:46:34-08:00 |

The hwmon log has no GPU power channel. nvidia-smi temperature samples were sparse and often between phases; the peaks above are the ones to use. No Xid in either dmesg capture.

## Production downtime

| Event | Time |
|---|---|
| Health before the take, `loaded: true` | 2026-12-20T09:45:46-08:00 |
| `bench-gpu take` (`GPU_OWNER: grok maya-trial`), `llama-qwen4.service` stopped | **2026-12-20T09:45:48-08:00** |
| `bench-gpu free` (`GPU_OWNER: free`) | **2026-12-20T10:15:34-08:00** |
| Health after the free, `loaded: true`, service `strata` | **2026-12-20T10:15:52-08:00** |

Take to free is **29 min 46 s**. Health was back **18 s** after the free, **30 min 4 s** after the take. Rechecked from home at 2026-12-20T10:22:59-08:00: `http://10.0.0.20:8040/health` still `loaded: true`, and `bench-gpu status` still `serving qwen4 on strata (card 1, port 8040)` with that same 10:15:34 owner line. `llama-qwen4.service` active.

## DeepSeek V4.1 Flash 1214 from NVMe

No speed number. `maya-ds4` failed to compile for these cards, so the existing GGUF was never loaded. Production Qwen4 was not stopped.

The file is already on the bench: `~/models/dsv41-1214/pruned-192`, AtomicChat 1214 IQ2_XXS pruned to ISTA's 192 kept experts, 182.8 GB across seven shards. Strata on this same pair of 1080 Tis ran that pack at 6.03 tok/s, and 6.92 tok/s with DSpark, by streaming experts from NVMe (`~/engines/dsv41-1214-results/RESULTS.md`). No new weights were downloaded. A Maya pack stub is at `~/models/maya/dsv41-1214-pack` (`ds4.txt`, `tensors.txt`, `engram.bin`, tokenizer). It was not used, because there is no engine binary.

The earlier `maya-ds4` build process was gone and had left no log and no binary. Rebuilt in the foreground at 2026-12-20T11:25:37-08:00:

```
PATH includes ~/maya/.venv/bin (cmake 4.5.1, ninja)
cmake --build /home/dino/maya/build --target maya-ds4 --parallel 4
```

The tree was already configured for this box: `CMAKE_CUDA_ARCHITECTURES=61`, nvcc `/home/dino/cuda-12.9/bin/nvcc`, host compiler `/usr/bin/g++-14`. `--parallel 4` matches the job cap Maya's own setup uses. Ninja stopped on the first new CUDA file, four seconds later, exit 1. `~/maya/build/maya-ds4` still does not exist.

Exact error, from [logs/ds4-build.log](logs/ds4-build.log):

```
/home/dino/maya/src/ds4/ds4_fitq.cu(2390): error: identifier "__nanosleep" is undefined
              __nanosleep(100);
              ^

1 error detected in the compilation of "/home/dino/maya/src/ds4/ds4_fitq.cu".
ninja: build stopped: subcommand failed.
```

The call is in device code, kernel `fitq_wait_kernel`:

```cuda
__global__ void fitq_wait_kernel(const unsigned* __restrict__ wait_ptr, unsigned wait_val) {
    if (threadIdx.x == 0 && blockIdx.x == 0) {
        while (true) {
            unsigned v;
            asm volatile("ld.global.acquire.sys.b32 %0, [%1];" : "=r"(v) : "l"(wait_ptr));
            if (v == wait_val) break;
            __nanosleep(100);
        }
        fitq_pdl_trigger();
    }
}
```

CUDA 12.9 declares `__nanosleep` only in `crt/sm_70_rt.hpp` (and the sm_80, sm_90, and sm_100 headers). There is no sm_61 runtime header. nvcc was generating `arch=compute_61,code=[compute_61,sm_61]`, so the identifier is not in scope. That intrinsic is the `nanosleep.u32` PTX instruction, which starts at compute capability 7.0. Pascal cannot compile this kernel as written. The bench was not started, and the GPU was not taken.

Health after the failed build, still from before any take: `http://10.0.0.20:8040/health` returned `"loaded": true`, service `strata`, model `qwen4-35b-a3b`. `GPU_OWNER` stayed `serving qwen4 on strata (card 1, port 8040) 2026-12-20T10:15:34-08:00`.

## Files

Raw logs from `~/models/maya/trial-logs/` on the bench are in [logs/](logs/): both bench repeats, engine logs, setup logs, configs, sha256 files, hwmon, nvidia-smi, dmesg before/after, the network grep, milestones, driver.log, and `ds4-build.log` from the failed `maya-ds4` compile.
