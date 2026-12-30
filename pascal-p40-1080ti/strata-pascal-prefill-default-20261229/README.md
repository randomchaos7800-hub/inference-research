# Strata: faster prompt reading by default on Pascal, first check, 2026-12-29

**Question:** Strata can lend VRAM from its expert pool to read long prompts in bigger pieces. Pascal cards only get this if you set `NCX_PP_CHUNK`. What happens if it is on by default? The change is two lines, one of them a comment ([patch](build/candidate.patch)), on top of the open PR [#11636](https://github.com/Niko1221/Strata/pull/11636).

**Short answer: it turns on by itself, the hidden phrase was found every time, and there were no driver errors. One of the two long prompts gave a different text than main.** This is an unfinished check. The speeds below are for a model read from the SSD, not for normal use.

| NemoChonk 95B Compact, GTX 1080 Ti, tok/s | main | candidate |
|---|--:|--:|
| 4,802-token prompt | 62.3 | 194.8, 191.5 |
| 16,384-token prompt | 66.4 | 239.1, 246.3 |
| First short reply after the 16K prompt | 5.9 | 6.6, 8.6 |

One number per run. A shorter first run of the candidate gave 186.6 on the 4.8K prompt. **Do not read this as "three times faster".** With no RAM for the model, main reads the same experts from the SSD again for every small piece of the prompt, so it suffers most here. Reply speeds rose through the session on both builds, so they don't compare the builds either. With 30 GB of the model in RAM, the gain on this card was [about 70 to 80% with #11636 and the setting on by hand](../strata-0.2.44-gen3-20261226/), and the first reply after a long prompt was slower (27 down to 23 tok/s). That test ran in a different PC (i7-9700K). It is the one that counts, and it has to be repeated for this exact build.

## Text at temperature 0
| Prompt | main | candidate |
|---|---|---|
| 16K | A | A, A |
| 4.8K | B (64 tokens) | C, C, C (65 tokens) |
| Short prompt, repeated 4 or 6 times per run | same every time | same in 15 of 16 |

- At 4.8K both texts end in the right phrase. The thinking before it is worded differently. We saw the same two texts on 12-26, switching with other settings, and on that day main gave text C. So this prompt sits on a near-tie between two words.
- One candidate run worded one short reply differently, right after the 4.8K prompt. The second candidate run did not. We saw changes like that on main too on 12-26.
- We have not measured whether the change moves the model's predictions. That needs a KLD or Golden-36 run.

## Not done
- **Second main run:** stopped partway, because the card was needed for something else. So main has one run, not two.
- #11636 without our line, drafting switched on ([#12395](https://github.com/Niko1221/Strata/issues/12395) reports a crash on that path), unit tests, and the full speed test with the model in RAM.
- **The P40, which this change would also affect.** On 12-28 the bigger pieces gave no gain there with the IQ2_XXS file (120 against 122 tok/s), and together with #12173 they cut 250 tok/s to 187 ([receipt](../pr12173-prompt-speed-20261228/)).

## What went wrong
- **We ran Strata's unit test on the wrong card.** `nc_unit_test` uses the GPU. We thought it didn't, and started it without choosing a card. One copy ran on the P40 next to our 95B for 56 minutes. The 95B stopped answering and the PC had to be restarted. Two copies crashed. Those results are void ([logs](build/void-unit-tests/)).
- **The first two starts ran out of memory.** We capped our test at 4 GB of RAM, then 5.6 GB, because two other models were loaded. The engine needs more than that for a few seconds at start. A small helper ([sec1map.c](harness/sec1map.c)) now lets it read that part straight from the file. The engine was not changed, and every run in the table used the helper.

## Setup
- GTX 1080 Ti 11 GB, PCIe at 8 GT/s under load, Threadripper 1920X, openSUSE Tumbleweed. Two other models stayed loaded on the other cards; they were busy for 11 seconds in total during our requests.
- main `60ae5d102`; candidate `1d9d9b618` = #11636 (`c39ccfd57`) merged with main, plus the patch. CUDA 12.9, sm_61. File checksums are in each `result.json`.
- `ncx --serve --model NemoChonk-Nano-95B-A7B-Compact.strata --ctx 131072 --ram-gib 0 --prefix-cache 0`. Order: main, candidate, candidate, main (stopped).
- Each run first checks that only this card is visible ([pin41.py](harness/pin41.py)). Peak 67 °C, never less than 6.2 GB of RAM free.
- `check_no_ggml.py` and `check_no_mmq.py`: clean on the candidate.
