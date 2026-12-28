# Tesla P40: open driver (nvdriver) against NVIDIA's own, Qwen4 35B, 2026-12-27

**Question:** how fast does a Tesla P40 run Qwen4 35B on nvdriver tonight, and what does the same card do on NVIDIA's own driver?

**Short answer**
- **NVIDIA stock 580.178.04: 70.8 tok/s**, and a 4.8K prompt read at 965 tok/s. This is the target.
- **nvdriver v3.3.5 test build: 12.1 tok/s and 233 tok/s.** Stock is 5.8x faster on replies and 4.1x faster on prompts.
- **The memory clock is the visible difference.** Both runs report 1531 MHz on the core. Stock runs the memory at 3615 MHz, nvdriver leaves it at the 405 MHz boot clock.
- **The answers are the same.** All five replies and all three long-prompt answers match word for word on both drivers.

## Results
Median of five 256-token replies. Each prompt hides a passphrase, found every time.

| | nvdriver v3.2 | nvdriver v3.3.5 | NVIDIA stock |
|---|--:|--:|--:|
| Core clock under load, reported | 531 MHz | 1531 MHz | 1531 MHz (1468 at the power cap) |
| Memory clock under load, reported | 405 MHz | 405 MHz | 3615 MHz |
| Replies, tok/s | 11.3 | **12.1** | **70.8** |
| Each reply | 11.3, 11.6, 10.8, 11.9, 11.0 | 12.1, 12.4, 11.6, 12.8, 11.8 | 70.8, 73.0, 67.9, 75.1, 69.2 |
| 4K prompt, tok/s | 233 | | |
| 4.8K prompt, tok/s | | **233** | **965** |
| 16K prompt, tok/s | not finished | 247 | 925 |
| 32K prompt, tok/s | not finished | 229 | 896 |
| Peak temperature | 30 C | 40 C | 54 C |
| Power under load, average / peak | no reading | 81 / 147 W | 179 / 263 W |
| ECC, reported | on (see limits) | on (see limits) | off |

## Reading it
- Raising the core from 531 to 1531 MHz on nvdriver gave 7% on replies and nothing on prompts. Stock at the same reported core clock is several times faster. Both fit a card that is waiting for its memory.
- That is strong evidence, not proof. The two drivers may differ in other ways, and nvdriver's clocks are its own readings.
- On stock the card reached its 250 W power cap in 8 of 81 loaded samples, all after the 4.8K prompt.

## Setup
- Tesla P40 24 GB (sm_61), PCIe Gen3 x16, blower at 60%. Threadripper 1920X, 64 GB DDR4-2666 on four channels, NUMA on. The P40 is on die 0.
- Qwen4-35B-A3B UD-IQ4_NL with MTP drafting, Strata engine 0.1.94 (CUDA 12), int8 KV, greedy, 131,072 context. All 10,240 experts were on the card. The same engine, model, flags and default CPU cores each time.
- The production model on another card was idle in the v3.2 run and stopped in the other two.
- v3.3.5 is a test build, not a release.

## Limits and failures
- **One run per driver**, five replies each, on one card. The order was not alternated.
- **First stock attempt: void** (`runs/void-stock-wrong-card/`). Strata's `--gpu 0` overrides `CUDA_VISIBLE_DEVICES`, so it ran on a GTX 1080 Ti. Its 66 tok/s is not a P40 number. The rerun checks that the model is loaded on the P40.
- **v3.2 run:** stopped before 16K finished, and its JSON summary is missing because the folder was moved too early. The numbers come from the log.
- **ECC:** nvdriver reported "Enabled" and stock "Disabled". We believe the nvdriver value is a stale reading but have not checked it.
- The script marks the long-prompt answers `coherent=False` because they are too short for its text check. The passphrase is what counts there.

## Files
`harness/` has the scripts. `runs/*/gpu.csv` has clocks, power and temperature, about once a second (every 2 seconds for v3.2). `runs/*/q4-iq4nl.log` has the speeds. GPU IDs were removed.

