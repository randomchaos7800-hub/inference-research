# Two models on one old box, overnight: about 11 hours without a restart, 2026-12-29/30

**Question:** with both models loaded on one 2017-era machine, do they keep running through a night of real work?

**Short answer**
- **Both engines ran the whole time:** from the 19:17 reboot (new driver build) to past 06:00, no restart of either service, and no GPU errors in the kernel journal while the engines ran (0 Xid, 0 NVRM errors). The boot itself, at 19:17:50, before either engine started, logged 3 correctable PCIe (AER) errors: one from the GTX 1080 Ti that runs Qwen4, one from the CPU's root complex, one from the AMD security processor. None after that.
- **NemoChonk 95B on the Tesla P40: 2,042 replies, 416,840 tokens.** Median 37.3 tok/s on replies of 200 tokens or more (960 replies). Most of the night it was playing our tower defense game for a playtest.
- **Qwen4 35B on a GTX 1080 Ti: 149 replies, 30,446 tokens, but 43 of those replies (22,016 tokens) were our own speed check,** which asks for 512 tokens every 15 minutes. **Real traffic: 106 replies, 8,430 tokens, median 55.2 tok/s** on the 16 replies of 200 tokens or more. A quiet night for it. (Corrected the same day: the first version gave 73.7 tok/s as Qwen4's median, which was mostly the speed check.)
- **Cold.** The box sits in a shed. Tesla P40 at most 24 C all night (mean 16.5 C), GTX 1080 Ti at most 44 C, CPU at most 42 C.

**Failures included:** 145 of the 2,042 replies from the 95B stopped at the request's own token limit (`length`). The playtest harness asked for at most 400 tokens, and when the model was still thinking at 400 there was no answer. The proxy logged 147 of those requests as 502 errors. That is our harness setting, not the engine. The engine did not crash or restart. Qwen4 had 46 replies stop at their limits: 43 are the speed check (see above), and 3 asked for 5 tokens.

## Box
- Threadripper 1920X (2017), 64 GB DDR4-2666, no swap. In a shed in Spokane in December, with a box fan pulling air across it.
- GTX 1080 Ti 11 GB (2017): Qwen4 35B-A3B on Strata, our production build.
- Tesla P40 24 GB (2016): NemoChonk Nano 95B-A7B Compact on Strata 0.2.44 server. Same settings as [two-models-one-box-20261228](../two-models-one-box-20261228/).
- Open nvdriver kernel module v3.6.9 test build with NVIDIA's 580.178.04 userspace. A third card (another GTX 1080 Ti) was mostly idle.

## Files
- `replies-big.txt`, `replies-qwen4.txt`: every finished reply from each engine's own log since boot (time, tokens, seconds, speed, stop reason). Request IDs and expert-cache details were cut.
- `temps.csv`: the box's temperature and power logger, one sample every ~5 s, 19:20 to 06:12 (7,676 samples). Columns: `g0a` = GTX 1080 Ti running Qwen4, `g0b` = Tesla P40 running the 95B, `g41` = the spare card.
- `summarize.py` makes `summary.txt` from those files alone.
- `speedcheck-requests.txt`: start and end times (Unix seconds) of the 43 speed-check requests, from the home proxy's log. `split_speedcheck.py` uses them to split Qwen4's replies into speed check and real traffic.

## Notes
- Speeds are each engine's own number for the reply. Replies under 200 tokens are left out of the medians because fixed start-up time makes them look slow.
- The "replies" count leaves out 9 one-token health checks per engine (one per hour from our patrol script).
- The 95B's reply speed (37.3) is lower than the 52.7 in [nemochonk-dmtp5-p40-20261228](../nemochonk-dmtp5-p40-20261228/): this is real traffic with long game-state prompts, sampling and thinking, not a fixed benchmark prompt.
- Correction, same day: Qwen4's numbers included 43 replies from our own 15-minute speed check. Its real traffic was 106 replies, 8,430 tokens and a median of 55.2 tok/s, not the 73.7 first shown (which was mostly the speed check). Caught by a second reviewer while building the nightly version of this report.
- Correction, same morning: the first version of this page said "0 AER lines" from `dmesg`. By then the bench's `dmesg` ring buffer had rolled past the boot, so it missed the 3 boot-time correctable errors above. `sudo journalctl -k -b` has them. Caught by a second reviewer.
- The first seconds of the boot log carry 03:17 times. That is the hardware clock (UTC) before time sync, not a restart.
