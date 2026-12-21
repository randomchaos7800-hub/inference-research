# nvdriver #545 stack restack3 (`b58fd1a2b`) — 2x GTX 1080 Ti hardware regression + #631 sweep (2026-12-20)

- **Host:** `cha0tikbench`, Linux `7.3.6-2-default`, NVIDIA `580.178.04` userspace
- **GPUs:** 2x GeForce GTX 1080 Ti (`10de:1b06`, rev a1, BDFs `0000:01:00.0` & `0000:02:00.0`, VBIOS `86.02.39.00.90`)
- **Tree:** `restack3/G` (`b58fd1a2b`, rebased cleanly onto `nvdriver/nvdriver` master `82d71d49b`), layers `#332` -> `#545` + 4 `@hardi-ux` GP107 commits -> `#476` -> `#483` -> `#530` -> `#1655`
- **Module params:** `runtime_engines=1 pci_target=* driver_version=580.178.04 gp10x_fan_pmu=1 gp10x_mclk_p0=3 gp10x_boost3=1` (warm load after production POST)
- **Production Qwen4 downtime:** ~8 min (`17:13:37` -> `17:21:23` PST); restored cleanly (`http://10.0.0.20:8040/health` `loaded: true`, `bench-fan-auto.timer: active`).

## Summary

| Check | Result |
|---|---|
| `insmod` + bind both GPUs | PASS (`rc=0`, 0 kernel warnings/errors) |
| CUDA smoke + P2P (`smoke.py`, `gp102-peerkill check`) | PASS (`devices 2`, rel_err `7.18e-7` / `1.08e-6`, P2P 256 MiB x5 `1.59 GB/s` byte-exact) |
| `ctxtime` x6 | PASS (cold `123.0 ms`, warm `39.7–44.4 ms`, destroy `6.5–10.8 ms`) |
| `cudnn_test.py` | fp32/transpose/batchnorm/LSTM/CNN PASS (`519 img/s`, loss `1.113`); pre-existing Pascal fp16 rel_err `4.42e-2` |
| `managed 192 200` | PASS (`0 failing checks`, 277.2 s) |
| `gdev_managed.py` | PASS (`concurrent_managed_access=1`, `gpu_read_mismatches=0`) |
| `revoke-probe 64 8` | PASS (`rounds=8`, `mib=64`, `fails=0`) |
| Boost 3.0 / MCLK P0 / PMU fan under load | PASS (card0 `1683 MHz / 5508 MHz / 862 mV / 248.5 W / 67 C / pwm 57`; card1 `1797 MHz / 5508 MHz / 881 mV / 248.5 W / 49 C`; `clocks.max.sm=1911 MHz`) |
| NVENC (`card0`, `card1`, `c0x2`, `x01`) + CUDA after | PASS (`18 GET_ENGINES_V2 count=10`, CUDA `SMOKE PASS`) |
| `#631` `cuDeviceGetAttribute` sweep (1..145) | Both cards: `CLOCK_RATE=1670500`, `MEMORY_CLOCK_RATE=5508000`, `GLOBAL_MEMORY_BUS_WIDTH=352`, `L2_CACHE_SIZE=2883584`, `MULTIPROCESSOR_COUNT=28`, CC `6.1` |
| `killstress.sh` x10 (3 concurrent matmul procs SIGKILLed) | PASS (`10/10` rounds `fresh_ctx=4.0`, `fresh_ctx_failures=0`, `kernel_errlines=0`, `taint 12288->12288`) |
| Clean `unbind` + `rmmod` | PASS (`unbind` rc=0 on both cards, `rmmod rc=0`, no reboot needed) |

## Files
- `run-restack3.log` — full run log
- `attr-631-restack3.txt` — full `cuDeviceGetAttribute` 1..145 sweep for both 1080 Tis
- `RESTACK3-kill.log` — 10-round kill-stress log
