# Dual-Pascal Qwen4 with Strata EP2, by james cook

**Author of the guide:** james cook ([@JamesCook31337](https://x.com/JamesCook31337) on X). Shared here with his permission. On 2026-12-21 he replied on X: "go nuts more the merrier ... happy to share with everyone. please do share it".

- [`PUBLIC_REPRO_GUIDE.md`](PUBLIC_REPRO_GUIDE.md): his guide, unchanged. Qwen4-35B-A3B on two GTX 1070 8 GB cards and 32 GB DDR3, going from 22 tok/s to 71-73 tok/s at 262K context, with a 1M-context preset that recalled 5/5. It includes his two C++ patches for Strata and his flags.
- [`REPRO_RESULTS_2x1080Ti.md`](REPRO_RESULTS_2x1080Ti.md): our reproduction of his stack on two 2017 GTX 1080 Ti 11 GB cards (PCIe 3.0 x8/x8, open-source nvdriver kernel module). 87-111 tok/s at 262K, and a 689K-token fill that recalled 5/5. P2P beat his host-mailbox mode by 14-17% on our board.

His logit-gather fix (temperature > 0 with MTP on two cards) is also in our upstream Strata EP2 PR, [Niko1221/Strata#9420](https://github.com/Niko1221/Strata/pull/9420), credited to him.

All the work in the guide is his. Questions about the guide go to him; questions about our numbers go to [@cha0tik](https://x.com/cha0tik).
