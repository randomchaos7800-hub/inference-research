# Backbone's first run on an NVIDIA card: one GTX 1080 Ti, 2026-12-30

**Question:** [@waghweb](https://x.com/waghweb) built [Backbone](https://github.com/mandarwagh9/backbone), which picks local models for a computer and runs them through llama.cpp. It had never run on an NVIDIA card. Does `backbone check` work on Pascal?

**Short answer: everything worked on the GTX 1080 Ti through CUDA.**

| Test, Qwen3.5 0.8B q4_k_m | Result |
|---|---|
| Writing, 128 tokens, card (CUDA, llama.cpp b13815-cuda12) | 264.9 and 266.1 tok/s |
| Reading a 3,857-token logbook and answering | 0.6 s, right answer ("Day 97") |
| Question about a picture | right shapes, colours and text |
| Same model on the CPU (Threadripper 1920X) | 46.5 and 49.1 tok/s |
| Image, SDXS 512 q8_0 | ran on the CPU, 5.3 s and 5.1 s, both pictures identical |

## What to know
- **Pictures ran on the CPU** because Backbone's image engine needs Vulkan, and this box has NVIDIA's compute userspace without a Vulkan driver. That's our setup, and the report says so correctly.
- **The other two cards were hidden on purpose.** The box has three cards (two GTX 1080 Ti, one Tesla P40), and two of them were serving models, so we ran Backbone in a device namespace that exposes only the spare 1080 Ti (bus 41:00.0). Backbone still listed the other two from the PCI bus, as `10de:1b06` and `10de:1b38`, "offers nothing usable", and suggested installing a graphics driver. For a card that is present but not accessible, a message saying so would be more accurate than a driver suggestion. That's a small note for Backbone, not a fault.
- **The first answer took 8.2 s** to read 24 tokens, including warm-up after a 35.4 s first load. Later answers on the same model loaded in 1.5 s.
- The card runs the open nvdriver kernel module (v3.6.9 test build) with NVIDIA's 580.178.04 userspace, which Backbone reported as driver 580.178.04, CUDA generation 6.1.

## How it was run
- Built from Backbone's source at commit `287a0ea` (`cargo build --release --locked`), the same commit we read before running it. Its only network calls are downloads from Hugging Face and llama.cpp / stable-diffusion.cpp releases on GitHub, with pinned hashes. It sent nothing.
- `run.sh`: the test-lane lock, a device namespace with only card 41, `backbone check --yes`, a one-hour limit. 13:09:54 to 13:15:33 PT. Downloads were about 1.3 GiB of models plus the engines.

## Files
`backbone-report.txt` and `backbone-report.png` (Backbone's own report and picture, unedited), `run.log` (the console output), `run.sh`.
