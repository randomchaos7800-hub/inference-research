# Strata: faster prompt reading by default on Pascal, first check, 2026-12-29

**Question:** Strata can lend VRAM from its expert pool to read long prompts in bigger pieces. Pascal cards only get this if you set `NCX_PP_CHUNK`. What happens if it is on by default? The change is two lines, one of them a comment ([patch](build/candidate.patch)), on top of the open PR [#11636](https://github.com/Niko1221/Strata/pull/11636).

**Short answer: on the 1080 Ti it turns on by itself, the hidden phrase was found in every run, and there were no driver errors.** One of the two long prompts was worded differently than on main, but main switches between the same two texts by itself. The speeds below are for a model read from the SSD, not for normal use. The P40 has not been tested.

| NemoChonk 95B Compact, GTX 1080 Ti, tok/s | main | #11636 alone | #11636 + this change |
|---|--:|--:|--:|
| 4,802-token prompt | 62.4, 64.0 | 62.7 | 201.1, 197.3 |
| 16,384-token prompt | 67.7, 65.7 | 64.6 | 238.0, 239.8 |
| First short reply after the 16K prompt | 4.3, 6.1 | 6.4 | 6.3, 5.9 |

One number per run, in the order main, change, change, main, then #11636 alone. Driver nvdriver v3.6.9.

**Do not read this as "three times faster".** With no RAM for the model, main reads the same experts from the SSD again for every small piece of the prompt, so it suffers most here. The reply speeds are held back by the SSD too and vary a lot, so they don't compare the builds. With 30 GB of the model in RAM, the gain on this card was [about 70 to 80% with #11636 and the setting on by hand](../strata-0.2.44-gen3-20261226/), and the first reply after a long prompt was slower (27 down to 23 tok/s). That test ran in a different PC (i7-9700K). It is the one that counts, and it has to be repeated for this exact build.

**#11636 alone does nothing on Pascal unless you set `NCX_PP_CHUNK`:** its log has no line about bigger pieces, and its speed is main's.

## Text at temperature 0
| Prompt | main | main, drafting on | #11636 alone | with this change | with this change, drafting on |
|---|---|---|---|---|---|
| 16K | A, A | not run | A | A, A | not run |
| 4.8K | B, B | **C** | B | C, C | C |
| Short prompt, same text as usual | 11 of 12 | 4 of 4 | 6 of 6 | 11 of 12 | 3 of 4 |

- At 4.8K both texts end in the right phrase. The thinking before it is worded differently. Main gives text C as well when drafting is on, and gave C on 12-26 with drafting off. So this prompt sits on a near-tie between two words.
- Now and then a short reply right after the 4.8K prompt is worded differently. That happened on main too.
- We have not measured whether the change moves the model's predictions. That needs a KLD or Golden-36 run.

## Drafting on
[#12395](https://github.com/Niko1221/Strata/issues/12395) reports a crash when drafting starts right after a prompt read in bigger pieces. We ran the change once with DMTP-5 on and the default sizes: no crash, 190.6 tok/s at 4.8K (main: 62.9). **This is a weak test:** the engine drafted only 2 tokens per request, and we did not use the settings from that report (`NCX_TMAX=64 NCX_SCRATCH_MAX=16`).

## Earlier the same evening, on driver v3.6.8
Main 62.3 and 66.4 (one run), the change 194.8, 191.5 and 239.1, 246.3. Same texts, and one short reply worded differently with the change. The second main run was stopped partway because the card was needed. Raw files: [runs-v368](runs-v368/).

## Unit tests
Strata's `nc_unit_test` passes on the 1080 Ti for all three builds: 67 checks each, none failed, about 6 seconds ([logs](build/unit-tests/)). The test that needs two cards was skipped.

## Not done
- The full speed test with the model in RAM, and the crash settings from #12395.
- **The P40, which this change would also affect.** On 12-28 the bigger pieces gave no gain there with the IQ2_XXS file (120 against 122 tok/s), and together with #12173 they cut 250 tok/s to 187 ([receipt](../pr12173-prompt-speed-20261228/)).

## What went wrong
- **We ran Strata's unit test on the wrong card.** `nc_unit_test` uses the GPU. We thought it didn't, and started it without choosing a card. One copy ran on the P40 next to our 95B for 56 minutes. The 95B stopped answering and the PC had to be restarted. Two copies crashed. Those results are void ([logs](build/void-unit-tests/)). Run on the right card, the same files pass.
- **The first two starts ran out of memory.** We capped our test at 4 GB of RAM, then 5.6 GB, because two other models were loaded. The engine needs more than that for a few seconds at start. A small helper ([sec1map.c](harness/sec1map.c)) now lets it read that part straight from the file. The engine was not changed, and every run in the table used the helper.

## Setup
- GTX 1080 Ti 11 GB, PCIe at 8 GT/s under load, Threadripper 1920X, openSUSE Tumbleweed. Two other models stayed loaded on the other cards; they were busy for 55 seconds in total during our requests, nearly all of it in the two main runs. #11636 alone had none and gave the same speeds as main.
- main `60ae5d102`; #11636 alone `c0110961e` (`c39ccfd57` merged with main); with this change `1d9d9b618`. CUDA 12.9, sm_61. File checksums are in each `result.json`.
- `ncx --serve --model NemoChonk-Nano-95B-A7B-Compact.strata --ctx 131072 --ram-gib 0 --prefix-cache 0`. Drafting runs add `--dmtp5 NemoChonk-Nano-95B-A7B-DMTP5.strata --spec 1` and `NCX_SPEC_MTP=1`.
- Each run first checks that only this card is visible ([pin41.py](harness/pin41.py)). Peak 67 °C, never less than 6.2 GB of RAM free.
- `check_no_ggml.py` and `check_no_mmq.py`: clean on the build with the change.
