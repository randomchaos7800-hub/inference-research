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

## Power cap check: nvdriver v3.5 test build, 23:09, two runs
v3.5 changes how the driver holds the card to its 250 W limit. Speeds and answers did not change: 70.0 and 70.6 tok/s, and all answers match stock word for word.

Loaded samples during the 16K and 32K prompts, one a second:

| | v3.4 | v3.5, run 1 | v3.5, run 2 | NVIDIA stock |
|---|--:|--:|--:|--:|
| 16K / 32K prompt, tok/s | 922 / 892 | 927 / 901 | 927 / 899 | 925 / 896 |
| Lowest core clock | 1303 MHz | 1480 MHz | 1468 MHz | 1468 MHz |
| Samples below 1531 MHz | 17 of 53 | 15 of 53 | 11 of 51 | 42 of 56 |
| Average power | 208 W | 222 W | 221 W | 189 W |
| Peak power | 279 W | 276 W | 284 W | 263 W |
| Samples above 250 W | 5 of 53 | 12 of 53 | 9 of 51 | 1 of 56 |
| Peak temperature | 56 C | 58 C | 61 C | 54 C |

The deep dips are gone, but **v3.5 goes over 250 W more often than v3.4 or stock**. Each driver reports its own power reading, and one sample a second misses short spikes.

Because of this, the machine went back to v3.4 the same night.

## Power cap check: nvdriver v3.6 test build, 2026-12-28 05:48, two runs
**Much closer to NVIDIA's driver, not equal yet.** Speeds and answers did not change: 70.2 and 70.0 tok/s, and all answers match stock word for word.

| | v3.5, two runs | v3.6, run 1 | v3.6, run 2 | NVIDIA stock |
|---|--:|--:|--:|--:|
| 16K / 32K prompt, tok/s | 927 / 901, 927 / 899 | 922 / 893 | 919 / 889 | 925 / 896 |
| Lowest core clock | 1480, 1468 MHz | 1468 MHz | 1455 MHz | 1468 MHz |
| Average power | 222, 221 W | 196 W | 202 W | 189 W |
| Peak power | 276, 284 W | 267 W | 262 W | 263 W |
| Samples above 250 W | 12 of 53, 9 of 51 | 4 of 53 | 5 of 50 | 1 of 56 |
| Peak temperature | 58, 61 C | 52 C | 55 C | 54 C |

- **ECC** now reads "Disabled", the same as on stock.
- **Idle, no model loaded:** 19 W, 531 MHz core, 405 MHz memory, PCIe Gen1 x16.
- **Idle, model loaded** (25 seconds, `runs/v36-idle/`): 54 W, 1531 / 3615 MHz, PCIe Gen3 x16. In short pauses of our stock run NVIDIA's driver read 46 to 54 W, also with memory at 3615 MHz. We have no long pause on stock to compare.
- **Under load:** PCIe Gen3 x16 in every sample.
- The production model was loaded and idle on another card in these runs, and stopped in the v3.5 and stock runs.

## Idle power check: nvdriver v3.6.6 test build, 2026-12-28 18:40
**The lower idle clock is back, but the empty P40 still draws 15.9 W.** NVIDIA's own driver idled at 9.2 W (one reading).

- 60 one-second readings, starting about 10 seconds after NemoChonk 95B was closed: 15.7 to 16.1 W, 35 C falling to 30 C.
- The first 6 readings were at 531 MHz and 706 mV. From the eighth on, all were at 139 MHz and 600 mV.
- v3.6.4 (also 139 MHz) drew 15.6 to 15.7 W, and v3.6.5 (531 MHz) 16.2 to 16.3 W.
- The 95B started again normally afterwards. No GPU errors (Xid).
- One reading, after a close only. The full power check was not repeated. Readings: `runs/v366-idle/idle.csv`.

## Idle power check: nvdriver v3.6.5 test build, 2026-12-28 18:01
**No saving: the empty P40 idles at 16.2 to 16.3 W, about 0.6 W more than on v3.6.4.** The build was meant to switch off more of the card at idle.

| Empty P40, sensors only, no `nvidia-smi` | v3.6.3a | v3.6.4 | v3.6.5 | NVIDIA stock |
|---|--:|--:|--:|--:|
| Before the first model, 60 s | 16.3 W | 15.7 W | 16.2 W | 9.2 W (one reading) |
| 15 to 90 s after a model was closed | 16.4 W | 15.6 W | 16.3 W | not recorded |
| Core clock at idle | 531 MHz | 139 MHz | 531 MHz | |

- The core clock is back at 531 MHz, as on v3.6.3a. That fits the extra power, but we did not test it separately.
- One wake and sleep worked normally: a 256-token reply at 90.9 tok/s, no GPU errors (Xid).
- One 60-second reading and one wake. The full power check was not repeated.

## Idle power check: nvdriver v3.6.4 test build, 2026-12-28 16:37
**The empty P40 now idles at about 15.7 W, 0.6 to 0.8 W less than on v3.6.3a.** NVIDIA's own driver idled at 9.2 W (one reading), so most of the gap is still there.

| Empty P40, sensors only, no `nvidia-smi` | v3.6.3a | v3.6.4 | NVIDIA stock |
|---|--:|--:|--:|
| Before the first model, 60 s | 16.3 W | 15.7 W | 9.2 W (one reading) |
| 15 to 90 s after a model was closed | 16.4 W | 15.6 W | not recorded |
| Core clock at idle | 531 MHz | 139 MHz | |

- The card was back at its idle level within 30 seconds of closing the model, with core voltage at 600 mV.
- One wake and sleep worked normally: a 256-token reply from the 30B model at 90.5 tok/s, the same as before. No GPU errors (Xid).
- One 60-second reading and one wake. The full power check was not repeated.

## Idle power check: nvdriver v3.6.3a test build, 2026-12-28 10:54
**This build tries to switch off unused parts of the P40 at idle. We measured no saving.**

| Empty P40, sensors only, no `nvidia-smi` | v3.6.2 | v3.6.3a | NVIDIA stock |
|---|--:|--:|--:|
| Before the first model, 60 s | 16.5 W | 16.3 W | 9.2 W (one reading) |
| After a model was closed | 16.6 to 17.0 W | 16.4 W | not recorded |

- The after-reading on v3.6.3a runs from 15 to 90 seconds after one 256-token reply from the 30B model. On v3.6.2 it followed longer runs, so the card was warmer.
- Clocks at idle are 531 / 405 MHz in both builds, mostly at 600 mV.
- The card woke and slept normally. The reply ran at 90.8 tok/s, the same as before, with no GPU errors (Xid). The full power check was not repeated.

## Idle power check: nvdriver v3.6.2 test build, 2026-12-28 07:33, four runs
**Idle power drops by about 1.5 W. Reply speed was unsteady, but v3.6.1 did the same when we repeated the test, so v3.6.2 is not the cause.** All answers match stock word for word in all eight runs.

| | Run 1 | Run 2 | Run 3 | Run 4 | v3.6.1, two runs |
|---|--:|--:|--:|--:|--:|
| Replies, median of 5, tok/s | 64.4 | 68.5 | 60.9 | 69.9 | 70.5, 69.3 |
| Slowest / fastest reply, tok/s | 43.8 / 70.0 | 66.5 / 74.0 | 58.3 / 64.4 | 67.1 / 74.1 | 66.9 / 74.6 |
| 16K / 32K prompt, tok/s | 910 / 878 | 906 / 876 | 906 / 877 | 908 / 878 | 910 / 881, 902 / 877 |
| Peak power | 246 W | 250 W | 242 W | 245 W | 243, 248 W |
| Samples above 250 W | 0 of 53 | 2 of 54 | 0 of 52 | 0 of 53 | 0 of 53, 0 of 51 |
| Lowest core clock | 1468 MHz | 1468 MHz | 1468 MHz | 1455 MHz | 1468 MHz |

- **Idle, no model loaded:** 16.5 W over 60 seconds, against 17.9 W on v3.6.1. In the minute after the first two runs and the 30B model: 17.0 W, against 18.5 W. Stock read 9.2 W, in a single reading.
- **Voltage at idle:** 600 mV in 53 of 60 readings and 706 mV in the other 7. v3.6.1 showed 706 mV, in one reading. Power was the same at both values.
- **The slow replies:** the core and memory clocks were at full speed, and power was lower than usual in both slow runs. Runs 3 and 4 also recorded CPU and disk use. In run 3, the slow one, the machine read about 100 MB from disk during the replies, against 13 MB in run 4. That may be the cause or a coincidence.
- **The same four runs on v3.6.1** (07:55, same order, no compiler or copy job running):

| v3.6.1 repeat | Run 1 | Run 2 | Run 3 | Run 4 |
|---|--:|--:|--:|--:|
| Replies, median of 5, tok/s | 70.0 | 68.0 | 44.3 | 68.3 |
| Read from disk during the replies | 4 MB | 465 MB | 516 MB | 220 MB |
| Peak power | 254 W | 255 W | 239 W | 240 W |
| Samples above 250 W | 1 of 54 | 1 of 52 | 0 of 53 | 0 of 54 |

- **Likely cause, not proven:** the test machine. Run 3 comes straight after a different 21 GB model in both tests, and it was the slowest run both times. In the slow v3.6.1 run the engine's CPU process was at 71% instead of about 100%. Its files may have been pushed out of memory and read back from disk. Disk reads alone do not explain it: run 2 read almost as much and was close to normal. The slow first run on v3.6.2 has no CPU log.
- **Idle at the same point,** about a minute after the 30B model: 16.6 W and mostly 600 mV on v3.6.2, 18.2 W and 706 mV on v3.6.1. The repeat has no idle reading from before the runs, because the sensors gave no values until the card was first used.

## Power cap check: nvdriver v3.6.1 test build, 2026-12-28 06:42, two runs
**It now stays under 250 W, like NVIDIA's driver.** 70.5 and 69.3 tok/s, and all answers match stock word for word.

| | v3.6, two runs | v3.6.1, run 1 | v3.6.1, run 2 | NVIDIA stock |
|---|--:|--:|--:|--:|
| 16K / 32K prompt, tok/s | 922 / 893, 919 / 889 | 910 / 881 | 902 / 877 | 925 / 896 |
| Lowest core clock | 1468, 1455 MHz | 1468 MHz | 1468 MHz | 1468 MHz |
| Average power | 196, 202 W | 189 W | 194 W | 189 W |
| Peak power | 267, 262 W | 243 W | 248 W | 263 W |
| Samples above 250 W | 4 of 53, 5 of 50 | 0 of 53 | 0 of 51 | 1 of 56 |
| Peak temperature | 52, 55 C | 51 C | 53 C | 54 C |

- **Cost:** long prompts read about 2% slower than on stock.
- **Idle, no model loaded:** 17.9 W before the runs and 18.5 W in the minute after, at 531 / 405 MHz and PCIe Gen1 x16. v3.6 also read 17.9 W before its runs, so idle power did not drop.
- **Idle, model loaded:** 53 W (54 W on v3.6).
- The production model was loaded and idle on another card, as in the v3.6 runs.

## Setup
- Tesla P40 24 GB (sm_61), PCIe Gen3 x16, blower at 60%. Threadripper 1920X, 64 GB DDR4-2666 on four channels, NUMA on. The P40 is on die 0.
- Qwen4-35B-A3B UD-IQ4_NL with MTP drafting, Strata engine 0.1.94 (CUDA 12), int8 KV, greedy, 131,072 context. All 10,240 experts were on the card. The same engine, model, flags and default CPU cores each time.
- The production model on another card was idle in the v3.2 run and stopped in the v3.3.5, v3.4 and stock runs.
- v3.3.5 to v3.6.6 are test builds, not releases.

## Limits and failures
- **One run per driver**, five replies each, on one card. The order was not alternated.
- **First stock attempt: void** (`runs/void-stock-wrong-card/`). Strata's `--gpu 0` overrides `CUDA_VISIBLE_DEVICES`, so it ran on a GTX 1080 Ti. Its 66 tok/s is not a P40 number. The rerun checks that the model is loaded on the P40.
- **v3.2 run:** stopped before 16K finished, and its JSON summary is missing because the folder was moved too early. The numbers come from the log.
- **ECC:** nvdriver up to v3.5 reported "Enabled" and stock "Disabled". v3.6 reports "Disabled".
- The script marks the long-prompt answers `coherent=False` because they are too short for its text check. The passphrase is what counts there.

## Files
`harness/` has the scripts. `runs/*/gpu.csv` has clocks, power and temperature, about once a second (every 2 seconds for v3.2). `runs/*/q4-iq4nl.log` has the speeds. GPU IDs were removed.

