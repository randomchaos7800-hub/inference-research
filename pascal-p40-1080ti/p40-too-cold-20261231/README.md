# Our P40 got too cold to run: 2026-12-31

**What happened:** the bench (Threadripper 1920X, two GTX 1080 Ti, one Tesla P40) lives in an unheated shed. On a 32 °F (0 °C) night the whole box froze, and after power cycles the P40 refused to start on our open driver. The cause was the driver's temperature check, not the card. On NVIDIA's stock driver the same card started at 1 °C and served our 95B model again.

Posted on X: https://x.com/cha0tik/status/2138623293464998221

| | |
|---|---|
| Shed ambient | 32 °F / 0 °C (thermometer in the shed, about 05:15) |
| P40 overnight, serving the 95B, our driver | 5 to 8 °C, mostly 6 (`temps-0300-0515.csv`, column `g0b_c`) |
| Last log line before the freeze | 04:15:52 PT. No Xid, oops, panic or OOM in the frozen boot's kernel log |
| After power cycles (04:34, 04:39), our driver | P40 temperature unreadable, card locked at first use |
| NVIDIA stock 580.178.04, 04:58 | P40 1 °C at boot, -1 °C lowest at idle (blower at full speed), 6 to 11 °C under load |
| Both models back | Qwen4 (1080 Ti) about 04:59, 95B (P40) 05:01:38 |

## The cause
Our open driver (nvdriver v3.6.9 test build, `nvidia_rs`) trusted die temperatures only from 1 to 125 °C. A reading of 0 °C or below came back as "no reading", and the overheat guard treated "no reading" the same as too hot. About one second after the P40's first use it set the overheat lock (`bringup note 4c470242 0000ffff` in both kernel logs, 04:35:03 and 04:40:32). The lock lasts for the whole boot, so every CUDA program got "the operation cannot be performed in the present state" (`cudaSetDevice(0)`). The same range check made the temperature unreadable in hwmon and in `nvidia-smi`.

The fix is to read the sensor as a signed value and accept -40 to 125 °C. It's with our driver lane, through the project's normal review. Until it lands, the bench runs NVIDIA's stock driver.

**Not explained:** the freeze at about 04:15 itself. The kernel log just stops after the routine 15-minute GPU check (`kernel-frozen-boot-tail.log`). The overheat lock explains why the P40 wouldn't start afterwards, not why the box froze.

## Timeline (PT)
- 04:15:52 last journal line; production requests stop between 04:15 and 04:25.
- 04:26 power cycle, 15 s off: the box didn't come back. 04:32 cycle, 60 s off: up 04:34. Qwen4 back; the P40 is locked (`kernel-p40-boot-2.log`).
- 04:39 warm reboot: same lock (`kernel-p40-boot-1.log`).
- 04:44 tried loading the stock module for the P40 only: it can't load beside `nvidia_rs`, because both register as "nvidia".
- 04:56 clean shutdown plus power cycle into stock mode (`stock-mode-switch.md`); stock loaded on all three cards at 04:58.
- 05:01:38 the 95B answers on the P40.

## Running on stock
- The model services ran through our driver's device-namespace launcher. A small shim (`gpu-launch`) keeps the same arguments: under stock it pins each program to its card by UUID and drops privileges; under `nvidia_rs` it runs the old launcher.
- One gotcha: Strata sets `CUDA_VISIBLE_DEVICES` from the config's `"gpu"` list in nvidia-smi numbering. Under our launcher each program saw one card (0); under stock all three are visible, so the 95B first landed on the busy 1080 Ti and ran out of memory. A stock copy of its config uses `"gpu": [1]`.
- First replies on stock (`speed-stock-0502.log`): Qwen4 62.1 tok/s on 600 tokens, the 95B 37.8 tok/s on 600 tokens. These are single requests, not a benchmark.

## Files
- `temps-0300-0515.csv`: the bench's 5-second temperature log, read from our driver's hwmon. GPU columns for the P40 are empty once its temperature became unreadable and under stock (no hwmon there).
- `p40-temp-stock-1hz.log`: the P40 watchdog's 1 Hz log under stock, from `nvidia-smi`. Under stock the `power_uW` field holds watts.
- `kernel-p40-boot-2.log`, `kernel-p40-boot-1.log`: the P40's kernel lines for the two locked boots (routine bring-up notes trimmed).
- `kernel-frozen-boot-tail.log`: the last kernel lines before the freeze.
- `speed-stock-0502.log`: the first replies on stock, from the model servers' own logs.
- `stock-mode-switch.md`: what changed for stock and how to switch back. `gpu-launch`: the shim.

## Update, 05:43: back on our driver, fix tested cold
Our driver lane shipped the fix as nvdriver v3.6.10 (commit `b95b44b5`, module sha256 `0462c813...6c99`, build ID `6c755017...fcae36`; v3.6.9 was build ID `8fbf6060...e8b6`. srcversion doesn't change for Rust-only builds, so it can't tell them apart). The running module's build ID matches the installed v3.6.10 file. The temperature is now read as a signed value and accepted from -40 to 125 °C. A reading of 0 °C or below no longer counts as overheating; a missing reading still locks the card.

- 05:34, clean shutdown plus a 30 s power cycle, shed still 32 °F. First open of the P40 was at 2 °C, so that boot didn't test the edge.
- To test it, we stopped the 95B and let the P40 idle on our driver. Its temperature went from 1 °C to **0 °C at 05:41:02**, reported cleanly (v3.6.9 returned "No data available" there). No overheat lock anywhere in the boot (`kernel-p40-v3610-boot.log`: no `4c470242`).
- 05:41:12, the 95B started with the P40 at 0 to 1 °C, and answered correctly at 05:42:10.
- Not tested: below 0 °C. The card bottomed out at 0 °C on our driver this time.
- One mistake of ours on the way back: our stock-mode scripts detected "stock driver loaded" by `/sys/module/nvidia`, which our driver also creates. Fixed before the reboot: they now check that `nvidia_rs` isn't loaded (`gpu-launch` here is the fixed version).

Files added: `kernel-p40-v3610-boot.log` (the P40's kernel lines on v3.6.10), `p40-temp-v3610-1hz.log` (watchdog log from 05:35, our driver's hwmon).

## Update, 08:27: merged upstream
The fix merged into nvdriver as [#5276](https://github.com/nvdriver/nvdriver/pull/5276) at 08:27 PT (16:27 UTC), about four hours after the freeze, after CodeRabbit, OpenAI Astra and xAI Grok all approved the exact head.
