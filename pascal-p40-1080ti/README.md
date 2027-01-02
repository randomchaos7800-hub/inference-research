# Pascal: Tesla P40 and GTX 1080 Ti

Receipts for both cards, starting with 1080 Ti baselines on the old i7-9700K machine and then on the Threadripper the P40 will run in.

- [`strata-0.2.44-20261226/`](strata-0.2.44-20261226/): Strata v0.2.44 on one GTX 1080 Ti: baselines, an engine version check, PRs #11385 and #11758, and a 65-minute soak. PCIe was stuck at Gen1.
- [`strata-0.2.44-gen3-20261226/`](strata-0.2.44-gen3-20261226/): the same day at PCIe Gen3, one and two cards: baselines, nine PR tests, the #11003 rerun, NemoChonk prompt settings, and why Qwen4 gave 72 tok/s one day and 60 another. **Use these numbers over the Gen1 ones.**
- [`threadripper-20261226/`](threadripper-20261226/): the same 1080 Tis in a Threadripper 1920X: NemoChonk 95B Ultra on one card at 47 tok/s, two Qwen4 servers at 110 to 135 tok/s combined, and why default settings give 10.
- [`pr11385-retest-20261227/`](pr11385-retest-20261227/): the reworked #11385 on the Threadripper: NemoChonk 95B Ultra replies 3.3% faster, prompts 1.1% slower.
- [`p40-nvdriver-vs-stock-20261227/`](p40-nvdriver-vs-stock-20261227/): Tesla P40 with Qwen4 35B: 70.2 tok/s on the open driver (nvdriver v3.4 test build) and 70.8 on NVIDIA's, same answers. Earlier that evening, with the memory clock stuck, 12.1.
- [`p40-strata-11866-20261227/`](p40-strata-11866-20261227/): the Tesla P40 start crash from Strata #11866 does not happen on ours, on nvdriver or on NVIDIA's driver.
- [`threadripper-2666-numa-20261227/`](threadripper-2666-numa-20261227/): RAM at 2666 with NUMA on. No clear change for models that fit the card, NemoChonk 95B Ultra a little slower at 42 to 46 tok/s, 38 when pinned to one die, and no clear gain from spreading its memory.
- [`maya-three-cards-20261227/`](maya-three-cards-20261227/): NemoChonk 95B across the P40 and two 1080 Tis with Project Maya: 20 of 20 answers right.
- [`p40-models-nvdriver-v34-20261227/`](p40-models-nvdriver-v34-20261227/): the P40 at full clocks on Glimmer, Qwen4 and NemoChonk: about level with a 1080 Ti or slower on models that fit both.
- [`nemotron-lightning-30b-p40-20261228/`](nemotron-lightning-30b-p40-20261228/): Nemotron 3.5 Lightning 30B Q4_1 on one P40 with llama.cpp: about 90 tok/s, all answers right.
- [`nemochonk-dmtp5-p40-20261228/`](nemochonk-dmtp5-p40-20261228/): NemoChonk 95B Compact with its draft model on one P40: 38 to 53 tok/s with tuned settings.
- [`dense-models-p40-20261228/`](dense-models-p40-20261228/): dense models on one P40: Qwen3.8-27B Q4_K_M at 16 tok/s and Q6_K at 12, 27.5 and 21 with drafting, and Gemma 4 31B at 13.
- [`cascade3-30b-p40-20261228/`](cascade3-30b-p40-20261228/): Cascade 3 30B, a coding model, on one P40: 74 tok/s, 11 of 20 coding attempts passed.
- [`qwen4-35b-mac-comparison-20261228/`](qwen4-35b-mac-comparison-20261228/): Qwen4 35B Q4_K_M in llama.cpp on one P40, 46 tok/s, against 86.5 on a Mac Studio M5 Max (run by @HormoneForge), with a script to run the same test on your Mac.
- [`pr12173-prompt-speed-20261228/`](pr12173-prompt-speed-20261228/): Strata PR #12173 makes NemoChonk GGUF prompts about twice as fast on the P40 and the 1080 Ti, with a check against main.
- [`two-models-one-box-20261228/`](two-models-one-box-20261228/): Qwen4 35B on a 1080 Ti and NemoChonk 95B on the P40, both answering at once from one PC: 66 and 55 tok/s at temperature 0, about 65 and 37 with normal sampling.
- [`big-vs-qwen4-week-2026/`](big-vs-qwen4-week-2026/): is the bigger model worth the wait? NemoChonk 95B (P40) against Qwen4 35B (1080 Ti) on real jobs from our own work, graded blind by two other models. Finished early, after 30 jobs in three days: big better in 19, Qwen4 in 5, 6 ties.
- [`q8-vs-q4-p40-20261229/`](q8-vs-q4-p40-20261229/): is Q8 faster than Q4 on a P40? Reading prompts, yes, by 8 to 15%. Writing replies, no, 30 to 33% slower. With perplexity.
- [`qwen4-p40-32k-loaded-20261229/`](qwen4-p40-32k-loaded-20261229/): Qwen4 35B on the P40 with 32K already in the chat: 64.5 tok/s, against 62.6 in an empty chat.
- [`p40-stock-vs-nvdriver-v368-20261229/`](p40-stock-vs-nvdriver-v368-20261229/): the P40 on nvdriver v3.6.8 against NVIDIA's own driver, same box and day: speed level, 51 against 47 W with the 95B loaded, 15.8 against 10.7 W with the card empty.
- [`strata-pascal-prefill-default-20261229/`](strata-pascal-prefill-default-20261229/): faster prompt reading switched on by default for Pascal in Strata: works on the 1080 Ti; speed with the model in RAM and the P40 still to be tested.
- [`strata-tp2-pr12914-two-1080ti-20270101/`](strata-tp2-pr12914-two-1080ti-20270101/): one Qwen4 over two 1080 Tis with Strata PRs #12889 and #12914: 107 to 111 tok/s on code when the model fits, against 90 to 100 for layer split. Direct card-to-card copies work, 6.8 GB/s, byte-exact.
- [`deepseek-v41-warm0-20270101/`](deepseek-v41-warm0-20270101/): DeepSeek V4.1 Flash (476B) now runs on one GTX 1080 Ti (8.3 tok/s) and on the P40 (8.1) with `DS4_WARM=0`. It hung on 12-22. PR #13008 fixes it without the setting (01-02).
- [`tenseries-vs-strata-p40-20270102/`](tenseries-vs-strata-p40-20270102/): Tenseries, an engine for old Pascal cards, against Strata on one P40 with the same files. Qwen4 35B: Tenseries 80 tok/s writing and 1,570 reading, Strata 50 to 56 and 900. NemoChonk 95B: Tenseries reads six times faster, Strata writes faster.
- [`strata-13046-p40-20270102/`](strata-13046-p40-20270102/): the NemoChonk drafting slowdown from Strata #13046 does not show on our P40: engines 0.1.96, 0.1.100 and 0.1.101 all write at 47 to 53 tok/s.
- [`strata-tp2-v0249-prs-two-1080ti-20270102/`](strata-tp2-v0249-prs-two-1080ti-20270102/): three Strata two-card PRs (#13287, #13211, #13212) on two 1080 Tis: 83 to 93 tok/s on code with the first, 30% faster reading with the second, and why the switch of the third does nothing in a normal start.
- [`glimmer-pascal-v0249-1080ti-20270102/`](glimmer-pascal-v0249-1080ti-20270102/): Muse Glimmer 1.5 on a 1080 Ti, our Pascal changes against Strata v0.2.49: ours writes 45% faster (21% at temperature 1.0), v0.2.49 reads prompts almost three times faster.

Earlier 1080 Ti work is in [`../gtx1080ti-nvdriver/`](../gtx1080ti-nvdriver/).
