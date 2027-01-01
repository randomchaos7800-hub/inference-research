# Muse Glimmer 1.5 30B on Pascal with Strata v0.2.49: Tesla P40 and GTX 1080 Ti, 2027-01-01

Strata v0.2.49 is the first release whose CUDA 12 download has Glimmer code for Pascal cards (GTX 10 series, Tesla P40). We ran that download as it is, on release day. No rebuild, no patches, no environment settings that change speed.

**Short answer**
- **Tesla P40 (24 GB), UD-Q4_K_XL: 285 tok/s reading a 4K prompt, 25 tok/s writing** at temperature 0, with the draft model on. Two starts gave the same result. At temperature 1.0 it writes at about 16.
- **GTX 1080 Ti (11 GB), IQ2_XS: 258 tok/s reading, 14 tok/s writing** at temperature 0, 12 at temperature 1.0. Also two starts.
- Everything fits in card memory at 32K context. No driver faults.

## Results

Writing is the median of five ordinary text prompts, 256 tokens each, with the range in brackets. Reading is a cold 4,096-token prompt.

| Card | Build | Draft model | Reading 4K | Writing, temp 0 | Writing, temp 1.0 |
|---|---|---|--:|--:|--:|
| **Tesla P40** | **UD-Q4_K_XL** | **on** | **285** | **25.0** (19.7 to 35.7) | **15.8** (13.8 to 23.2) |
| same, second start | UD-Q4_K_XL | on | 285 | 25.0 (19.6 to 35.6) | not run |
| Tesla P40 | UD-Q4_K_XL | off | 288 | 11.2 (11.1 to 11.9) | 9.5 (9.5 to 9.5) |
| Tesla P40 | IQ3_S | off | 296 | 12.2 (11.8 to 13.4) | 10.9 (10.9 to 10.9) |
| Tesla P40 | IQ3_S | on | 295 | 9.8 (8.9 to 13.8) | 7.0 (6.2 to 9.5) |
| Tesla P40 | IQ2_XS | off | 297 | 13.3 (12.6 to 14.2) | 11.8 (11.7 to 11.9) |
| Tesla P40 | IQ2_XS | on | 294 | 9.8 (8.4 to 12.7) | not run |
| **GTX 1080 Ti** | **IQ2_XS** | **off** | **258** | **13.8** (12.5 to 14.3) | **12.4** (12.3 to 12.4) |
| same, second start | IQ2_XS | off | 257 | 13.7 (12.4 to 14.3) | 12.0 (12.0 to 12.1) |
| GTX 1080 Ti, `--suffix 0` | IQ2_XS | off | 258 | 14.9 (14.9 to 14.9) | not run |

Strata's own launcher turns the draft model on for 24 GB cards and leaves it off on 11 GB cards. The bold rows copy that.

## What we noticed
- **The draft model more than doubles Q4 writing on the P40** (11.2 to 25.0), **but it slows the two smaller builds down** on ordinary text: IQ3_S 12.2 to 9.8, IQ2_XS 13.3 to 9.8. On a P40 with IQ3_S or IQ2_XS, try it off. Each of those is one start. After the 4K prompt it still helped a little (IQ3_S 10.9 to 12.8).
- **Draft speed depends on the text.** One of the five prompts reached 35.7 tok/s, another 19.7.
- **Text lookahead (`--suffix`) is on by default and costs a little on ordinary text** on the 1080 Ti: 13.8 against 14.9 without it. It pays off when the answer repeats earlier text: two such prompts ran at 20 and 26 tok/s with it on.
- **Reading short prompts of about 170 tokens:** Q4_K_XL about 300 tok/s, IQ3_S and IQ2_XS about 105 to 110 on the P40 and 110 on the 1080 Ti.

## Next to Niko's P40 row
The v0.2.49 release notes list a Tesla P40 at 32K, all in VRAM, temperature 0: UD-Q4_K_XL 120.5 reading and 18.1 writing, IQ3_S 151.2 and 8.2, IQ2_XS 149.6 and 8.1. Our 4K reading and our writing at temperature 0 are higher for all three, with the draft model on or off for the two smaller builds. Q4_K_XL without the draft model is slower than his (11.2). **This is not a like-for-like comparison:** we don't know his prompts, prompt lengths, draft setting or driver. His PC has 251 GB of RAM, ours has 62 GB.

## Checks
- Every answer to the 4K prompt contains the passphrase hidden in it, on both cards and all three builds.
- We read a sample of the answers. They are normal text. This is not a quality test.
- The same start settings gave the same text at temperature 0 both times. Turning the draft model or lookahead on or off changes the wording in most answers, also at temperature 0.

## Setup
- Threadripper 1920X, 62 GB RAM. nvdriver v3.6.10 (open Rust kernel driver) with NVIDIA's 580.178.04 userspace, not NVIDIA's own kernel module.
- Engine: official `strata-glimmer-0.1.101-linux-x86_64-cuda-cuda12.tar.gz`, sha256 `d6e47c47588494709a41b99213b773cc242e06546ef4f04bb084cc15390d05d9`, matches GitHub.
- Arguments: `--model M --ctx 32768 --parallel 1 --kv auto --serve`, plus `--draft F` where the table says on. The engine was driven directly, not through the app.
- Models, checksums match Hugging Face: `unsloth/Muse-Glimmer-1.5-30B-GGUF` UD-Q4_K_XL; `ISTA-DASLab/Muse-Glimmer-1.5-30B-GSQ-RCO-GGUF` IQ3_S, IQ2_XS and the DFlash-2 draft model (Q4_K).
- Card memory used: Q4_K_XL 18.1 GiB with the draft model, 15.8 without. IQ2_XS on the 1080 Ti 9.7 GiB.
- Clocks while busy: P40 1,531 MHz, 1080 Ti about 1,810 MHz. Hottest: P40 39 °C, 1080 Ti 68 °C.
- Both cards ran at the same time for part of the test, and another model was serving on a third card. The second Q4_K_XL start on the P40 ran with the test 1080 Ti finished, and matched the first.

## Failures and gaps
- **Three 1080 Ti starts are thrown out.** We stopped the first badly, and the next two started while it still held card memory: one ran out of memory, one pushed work to the CPU and wrote at 1.6 tok/s. Our mistake, not Strata's. The card was empty before the runs above.
- **Not run:** IQ3_S on the 1080 Ti, prompts over 4K, images, two cards, NVIDIA's own kernel driver.

Scripts and prompts are in [harness/](harness/), every number and answer in [results/](results/), engine output in [logs/](logs/).
