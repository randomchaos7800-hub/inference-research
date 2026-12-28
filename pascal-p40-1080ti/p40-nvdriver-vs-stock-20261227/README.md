# Tesla P40: open driver (nvdriver) against NVIDIA's own, Qwen4 35B, 2026-12-27

**Question:** how fast does a Tesla P40 run Qwen4 35B on nvdriver tonight, and what does the same card do on NVIDIA's own driver?

**Short answer (updated 22:45, same night)**
- **nvdriver v3.4 test build: 70.2 tok/s**, and a 4.8K prompt read at 954 tok/s. **NVIDIA stock 580.178.04: 70.8 and 965.** The gap is about 1%.
- **Earlier the same evening nvdriver v3.3.5 gave 12.1 and 233.** Its memory was stuck at the 405 MHz boot clock. v3.4 runs it at 3615 MHz, the same as stock.
- **The answers are the same.** All five replies and all three long prompt answers match word for word between v3.4, v3.3.5 and stock.

## Results
Median of five 256-token replies. Each prompt hides a passphrase, found every time.

| | nvdriver v3.2 | nvdriver v3.3.5 | nvdriver v3.4 | NVIDIA stock |
|---|--:|--:|--:|--:|
| Core clock under load, reported | 531 MHz | 1531 MHz | 1531 MHz (dips to 1303) | 1531 MHz (dips to 1468) |
| Memory clock under load, reported | 405 MHz | 405 MHz | **3615 MHz** | 3615 MHz |
| Replies, tok/s | 11.3 | 12.1 | **70.2** | **70.8** |
| Each reply | 11.3, 11.6, 10.8, 11.9, 11.0 | 12.1, 12.4, 11.6, 12.8, 11.8 | 70.2, 72.5, 67.3, 74.4, 68.6 | 70.8, 73.0, 67.9, 75.1, 69.2 |
| 4K prompt, tok/s | 233 | | | |
| 4.8K prompt, tok/s | | 233 | **954** | **965** |
| 16K prompt, tok/s | not finished | 247 | 922 | 925 |
| 32K prompt, tok/s | not finished | 229 | 892 | 896 |
| Peak temperature | 30 C | 40 C | 56 C | 54 C |
| Power under load, average / peak | no reading | 81 / 147 W | 197 / 279 W | 179 / 263 W |
| ECC, reported | on (see limits) | on (see limits) | on (see limits) | off |

## Reading it
- Raising only the core clock (v3.2 to v3.3.5) gave 7% on replies and nothing on prompts. Raising the memory clock (v3.3.5 to v3.4) gave the rest. The P40 was waiting for its memory.
- **Power:** the card's limit is 250 W. In the 16K and 32K prompts the core dipped in 17 of 78 loaded samples on v3.4, and in 8 of 81 on stock, where NVIDIA's tool names the power cap as the reason. v3.4 dips lower and averages more power. Each driver reports its own power, so the two may not compare exactly.

## Setup
- Tesla P40 24 GB (sm_61), PCIe Gen3 x16, blower at 60%. Threadripper 1920X, 64 GB DDR4-2666 on four channels, NUMA on. The P40 is on die 0.
- Qwen4-35B-A3B UD-IQ4_NL with MTP drafting, Strata engine 0.1.94 (CUDA 12), int8 KV, greedy, 131,072 context. All 10,240 experts were on the card. The same engine, model, flags and default CPU cores each time.
- The production model on another card was idle in the v3.2 run and stopped in the other three.
- v3.3.5 and v3.4 are test builds, not releases.

## Limits and failures
- **One run per driver**, five replies each, on one card. The order was not alternated.
- **First stock attempt: void** (`runs/void-stock-wrong-card/`). Strata's `--gpu 0` overrides `CUDA_VISIBLE_DEVICES`, so it ran on a GTX 1080 Ti. Its 66 tok/s is not a P40 number. The rerun checks that the model is loaded on the P40.
- **v3.2 run:** stopped before 16K finished, and its JSON summary is missing because the folder was moved too early. The numbers come from the log.
- **ECC:** nvdriver reported "Enabled" and stock "Disabled". We believe the nvdriver value is a stale reading but have not checked it.
- The script marks the long-prompt answers `coherent=False` because they are too short for its text check. The passphrase is what counts there.

## Files
`harness/` has the scripts. `runs/*/gpu.csv` has clocks, power and temperature, about once a second (every 2 seconds for v3.2). `runs/*/q4-iq4nl.log` has the speeds. GPU IDs were removed.

