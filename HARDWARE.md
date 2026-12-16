# Hardware

Everything in this repo ran on one of five machines. No datacenter GPUs, no cloud
instances, no dev kits — parts anyone can buy.

## The tower — primary inference rig (2026-04 → 2026-07-20, retired)

| Component | Spec |
|---|---|
| CPU | Intel Core Ultra 7 265F — 20c/20t, 5.3 GHz boost |
| GPUs | **2× RTX 5060 Ti 16 GB GDDR7** (Blackwell, SM_120) — 32 GB total VRAM |
| RAM | 32 GB DDR5 |
| Storage | 2 TB PCIe 4.0 NVMe |
| Base | CyberPowerPC GXi3400BSTV17 (off-the-shelf prebuilt) |

The second GPU landed 2026-04-20: baseline went 74 → 107+ tok/s and opened
tensor-parallel (TP=2) work. Much of the interesting research here is about what
SM_120 does and doesn't support in each serving stack — see
[gdn-blackwell](tower/gdn-blackwell/) and the [genesis replication
guide](tower/genesis/README.md).

## The mini-PC — where it started (CPU era)

| Component | Spec |
|---|---|
| Machine | Beelink EQI12 |
| CPU | Intel i5-1235U (10c/12t, laptop-class) |
| RAM | 32 GB |
| GPU | none — pure CPU inference |

10.4 tok/s on Gemma-4 26B with chronic swap thrashing. The point wasn't the number;
it was learning the whole stack before spending a dollar on GPUs.

## The laptop — CPU agent-fitness testbed (2026-08 →)

| Component | Spec |
|---|---|
| Machine | Dell XPS 15 9570 (2018-era) |
| CPU | Intel i7-8750H — 6c/12t Coffee Lake, **no AVX-VNNI** |
| RAM | 32 GB DDR4 |
| GPU | GTX 1050 Ti 4 GB — unused for these model sizes; pure CPU inference |

The tower was retired 2026-07-20 (GPUs sold). This machine carries the post-tower
question: what's the *floor* — can a used ~$500 laptop run a genuinely usable local
agent? See [kato-eval](dell/kato-eval/VERDICT.md).

## The ThinkPad — iGPU testbed (2026-10 →)

| Component | Spec |
|---|---|
| Machine | Lenovo ThinkPad P14s Gen 6 AMD |
| CPU / GPU | Ryzen AI 7 PRO 350 (Krackan Point), Radeon 860M iGPU — llama.cpp Vulkan |
| RAM | 64 GB DDR5-5600, 16 GB UMA carve-out |

A 35B MoE at 33–37 tok/s on integrated graphics. See [p14-krackan](p14-krackan/).

## The bench — GTX 1080 Ti test box (2026-12 →)

| Component | Spec |
|---|---|
| GPU | 2x GeForce GTX 1080 Ti 11 GB GDDR5X (Pascal GP102, 2017): the EVGA card the PC came with, plus a second used card from 2026-12-07; PCIe 3.0 x8/x8 off the CPU |
| CPU | Intel Core i7-9700K (8 cores) |
| Board | ASUS Prime Z390-A |
| RAM | **64 GB DDR4-2933** since 2026-12-15 (4x 16 GB: a Corsair Vengeance LPX pair and a Corsair Vengeance RGB Pro pair, all bought used) |
| OS | openSUSE Tumbleweed, kernel 7.3 |

Bought used as a complete PC for $400 on 2026-12-02; about $700 with the second card.

RAM history, because several results depend on it: 16 GB DDR4-3200 as bought (2x 8 GB); 48 GB DDR4-3200 from the week of 12-07 (a used 2x 16 GB LPX kit added); 64 GB from the evening of 12-15 (the 2x 8 GB replaced by a used 2x 16 GB RGB Pro pair). **It runs at 2933, not its rated 3200:** with the three different stick revisions mixed, the XMP 3200 profile corrupted data on the first boot (btrfs checksum errors within 70 s, one damaged block on disk). At 2933 it passed a 20-minute stress test and a full scrub. The 4% decode cost of the lower speed is measured in [gtx1080ti-nvdriver/ram-64gb-20261215/](gtx1080ti-nvdriver/ram-64gb-20261215/).

The bench runs the open-source
[nvdriver](https://github.com/nvdriver/nvdriver) kernel module with NVIDIA's 580.178.04
userspace, and NVIDIA's own module for comparison. See [gtx1080ti-nvdriver](gtx1080ti-nvdriver/).

## Serving stacks used across the repo

- **llama.cpp** — multiple builds tracked per experiment (CUDA 12.x variants noted in logs)
- **vLLM** — 0.20–0.23, including Genesis-patched builds for GDN/MTP on SM_120
- **SGLang** — SM_120 shootout, see [sglang-vs-vllm-sm120](tower/gdn-blackwell/sglang-vs-vllm-sm120.md)
- **TensorRT-LLM** — NVFP4 experiments, see [benchmarks](tower/benchmarks/)

Exact flags, versions, and environment for the tower's production deployment are in the
[genesis replication guide](tower/genesis/README.md).
