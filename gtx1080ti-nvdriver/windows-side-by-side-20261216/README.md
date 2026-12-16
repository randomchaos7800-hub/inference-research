# 2026-12-16: nvdriver-windows side-by-side, first recordings of stock 582.78 on a GTX 1080 Ti

Eric Hartford's method (nvdriver-windows#86): record what NVIDIA's driver says to the real GPU, replay it into nvdriver-windows against a mock GPU, any difference is a bug. Three recordings of stock 582.78 in our VFIO Windows VM (boot 560,809 transcript steps, disable/enable 320,887, shutdown 49,182), plus a `ReplayMmio` mock written and host-tested. Full write-up with method, findings and limits: [SIDE-BY-SIDE.md](SIDE-BY-SIDE.md); per-scenario statistics in `s*.stats.json`. Public note: nvdriver-windows#86 comment 7787770379.

Not published here: the transcripts themselves (register traffic derived from NVIDIA's driver; waiting on Eric's call about whether they belong in the project's `captures/`) and the raw QEMU traces (they contain VBIOS and ucode bytes and stay on the bench).
