# Strata issue #11866 on a Tesla P40: the start crash does not happen here, 2026-12-27

**Question:** [Strata #11866](https://github.com/Niko1221/Strata/issues/11866) reports that Qwen4 35B always crashes at start on a Tesla P40 ("layer 0 never rang"). Does it crash on ours?

**Short answer: no, on two different drivers.** We used the reporter's model, table and flags on the same engine version. We have not found the cause of their crash.

| | nvdriver v3.3.5, reporter's flags | nvdriver v3.3.5, our usual flags | NVIDIA stock 580.178.04, reporter's flags |
|---|--:|--:|--:|
| Windows of 1, 2, 3, 4 and 12 tokens | all ran | all ran | all ran |
| "never rang" errors | 0 | 0 | 0 |
| Five 256-token replies | 5 coherent | 5 coherent | 5 coherent |
| Replies, median tok/s | 8.3 | 8.3 | **41.8** |
| Prompt, tok/s (length) | 152 (4K), 142 (16K) | 146 (4K) | 310 (4.8K) |

The nvdriver speeds are low because its P40 memory clock is stuck at 405 MHz ([details](../p40-nvdriver-vs-stock-20261227/)). Do not read them as P40 speed.

## Setup
- Tesla P40 24 GB (sm_61), PCIe Gen3 x16, Threadripper 1920X, 64 GB DDR4-2666. Strata engine 0.1.94, CUDA 12 release package.
- Official `Qwen4-35B-A3B-Balanced-v3.strata`, converted locally, and official `PLE-Q8_0.gguf`. Both checksums match.
- Reporter's flags: `--ple-io direct --expert-cache auto --kv-grow --prefill 4096 --kv int8 --vision --max-context 131072 --spec 2`. No MTP drafting. About 94% of the experts fit on the card.
- Our usual flags: `--prefill auto`, without `--vision`, `--kv-grow` and `--ple-io direct`.

## What still differs from the report
- The driver version: theirs is 580.196.07.
- The conversation cache: `--conversation-cache-mib 4096` here, 125696 there. Theirs does not fit in our RAM.
- The machine: theirs is a dual Xeon E5-2680 v4 with 492 GB.

## Limits and failures
- One start per column.
- **32K prompt, nvdriver:** cut off by our script's own 180 second limit, not a crash. We stopped the second nvdriver run after its 4K prompt.
- **First stock attempt:** never loaded the model, because our script's time limit was too short. Not included.
- **Hidden passphrase:** returned at 4K and 16K on nvdriver. In the 4.8K prompt on stock the model found the note, called it a prompt injection and refused to repeat it.
- The replies are worded differently on the two drivers. The two runs kept slightly different numbers of experts on the card (9,673 and 9,648), and Strata says the card and the CPU round differently. We did not check whether that is the reason.
- The scripts mark short passphrase answers `coherent=False`. Ignore that.

GPU IDs were removed from the logs.
