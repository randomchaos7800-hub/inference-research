# Pascal: Tesla P40 and GTX 1080 Ti

Receipts for both cards, starting with 1080 Ti baselines on the old i7-9700K machine and then on the Threadripper the P40 will run in.

- [`strata-0.2.44-20261226/`](strata-0.2.44-20261226/): Strata v0.2.44 on one GTX 1080 Ti: baselines, an engine version check, PRs #11385 and #11758, and a 65-minute soak. PCIe was stuck at Gen1.
- [`strata-0.2.44-gen3-20261226/`](strata-0.2.44-gen3-20261226/): the same day at PCIe Gen3, one and two cards: baselines, nine PR tests, the #11003 rerun, NemoChonk prompt settings, and why Qwen4 gave 72 tok/s one day and 60 another. **Use these numbers over the Gen1 ones.**
- [`threadripper-20261226/`](threadripper-20261226/): the same 1080 Tis in a Threadripper 1920X: NemoChonk 95B Ultra on one card at 47 tok/s, two Qwen4 servers at 110 to 135 tok/s combined, and why default settings give 10.
- [`pr11385-retest-20261227/`](pr11385-retest-20261227/): the reworked #11385 on the Threadripper: NemoChonk 95B Ultra replies 3.3% faster, prompts 1.1% slower.
- [`p40-nvdriver-vs-stock-20261227/`](p40-nvdriver-vs-stock-20261227/): first Tesla P40 speeds. Qwen4 35B at 70.8 tok/s on NVIDIA's driver and 12.1 on an nvdriver test build whose memory clock is still at 405 MHz.
- [`p40-strata-11866-20261227/`](p40-strata-11866-20261227/): the Tesla P40 start crash from Strata #11866 does not happen on ours, on nvdriver or on NVIDIA's driver.
- [`threadripper-2666-numa-20261227/`](threadripper-2666-numa-20261227/): RAM at 2666 with NUMA on. No clear change for models that fit the card, NemoChonk 95B Ultra slower at 42 to 46 tok/s, and 38 when pinned to one die.
- [`maya-three-cards-20261227/`](maya-three-cards-20261227/): NemoChonk 95B across the P40 and two 1080 Tis with Project Maya: 20 of 20 answers right.

Earlier 1080 Ti work is in [`../gtx1080ti-nvdriver/`](../gtx1080ti-nvdriver/).
