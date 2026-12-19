### Decode / prefill / TTFT (medians; spread = (max-min)/mean)

| Config | load s | decode empty ctx tok/s (n) | spread | TTFT s (short) | prefill 2441 tok/s | decode @2441 cached tok/s | 32K prefill tok/s | 32K decode tok/s | 32K needle | VRAM hit (decode) |
|---|---|---|---|---|---|---|---|---|---|---|
| compact | 22.3 | **15.25** (15.46, 15.25, 15.25, 15.26, 15.25) | 1.3% | 0.85 | 67.84 | 20.61 (19.57, 20.68, 20.61) | 67.97 | 17.561 (109 tok) | pass | 0.4651 |
| compact-dmtp5 | 21.2 | **13.74** (13.87, 13.74, 13.74, 13.74, 13.74) | 1.0% | 0.92 | 67.94 | 20.08 (19.21, 20.08, 20.08) | 67.51 | 15.12 (109 tok) | pass | 0.4021 |
| ultra | 34.6 | **15.20** (15.27, 15.20, 15.19, 15.20, 15.20) | 0.5% | 1.11 | 73.37 | 29.79 (27.49, 29.91, 29.79) | 74.02 | 14.029 (102 tok) | pass | 0.6535 |
| ultra-dmtp5 | 28.2 | **13.03** (13.07, 13.03, 13.03, 13.03, 13.02) | 0.4% | 1.24 | 72.24 | 27.62 (26.25, 27.86, 27.62) | 73.63 | 12.093 (102 tok) | pass | 0.5764 |
| compact-dmtp5-spec1 | 24.7 | **13.73** (13.86, 13.74, 13.73, 13.73, 13.73) | 0.9% | 0.93 | 66.71 | 30.32 (27.74, 30.32, 30.35) | - | - | not run | 0.4021 |
| ultra-dmtp5-spec1 | 28.7 | **13.09** (13.13, 13.09, 13.09, 13.08, 13.09) | 0.4% | 1.24 | 72.24 | 38.21 (32.66, 38.21, 38.79) | - | - | not run | 0.5764 |
| compact-spec1 | 18.3 | **15.27** (15.47, 15.27, 15.27, 15.27, 15.27) | 1.3% | 0.84 | 67.99 | 30.33 (28.07, 30.33, 30.40) | - | - | not run | 0.4651 |
| compact-cpu7 | 18.9 | **28.41** (28.82, 28.41, 28.51, 28.27, 27.84) | 3.4% | 0.83 | 67.63 | 29.39 (29.18, 29.82, 29.39) | - | - | not run | 0.6918 |
| compact-cpu7-full | 23.2 | **28.40** (28.81, 28.40, 28.49, 28.26, 27.84) | 3.4% | 0.83 | 67.82 | 29.62 (28.98, 29.83, 29.62) | 68.0 | 28.109 (109 tok) | pass | 0.6918 |
| ultra-cpu7 | 28.9 | **26.96** (28.74, 27.43, 26.84, 26.90, 26.96) | 6.9% | 1.11 | 73.99 | 31.99 (30.39, 31.99, 32.02) | - | - | not run | 0.8083 |
| compact-cpu4 | 18.7 | **26.83** (26.89, 26.89, 26.83, 26.61, 26.30) | 2.2% | 0.83 | None | - | - | - | not run | 0.6918 |
| compact-cpu6 | 18.3 | **28.12** (28.46, 28.12, 28.19, 27.95, 27.54) | 3.3% | 0.83 | None | - | - | - | not run | 0.6918 |
| compact-cpu8 | 16.2 | **28.45** (28.93, 28.45, 28.58, 28.34, 27.91) | 3.6% | 0.83 | None | - | - | - | not run | 0.6918 |

### Greedy parity (token-position agreement; prefix = exact leading match)

| Config | prompt | official gen | vs llama.cpp ref: prefix / positionwise | vs 12-17 hand port: prefix / positionwise | note |
|---|---|---|---|---|---|
| compact | raw_france | 32 (length) | 2/32 · 5/32 | 2/32 · 5/32 | prompt_len 6 |
| compact | chat_australia | 26 (stop) | 3/20 · 7/20 | 3/20 · 7/20 | prompt_len 27 |
| compact | chat_time_math | 64 (length) | 2/64 · 2/64 | 2/64 · 2/64 | prompt_len 30 |
| compact | chat_code_bal | 64 (length) | 8/64 · 8/64 | 8/64 · 8/64 | prompt_len 36 |
| compact | dsa_2500_needle | 49 (stop) | 10/43 · 12/43 | 10/43 · 12/43 | prompt_len 2469 |
| compact-dmtp5 | raw_france | 32 (length) | 2/32 · 5/32 | 2/32 · 5/32 | prompt_len 6 |
| compact-dmtp5 | chat_australia | 26 (stop) | 3/20 · 7/20 | 3/20 · 7/20 | prompt_len 27 |
| compact-dmtp5 | chat_time_math | 64 (length) | 2/64 · 2/64 | 2/64 · 2/64 | prompt_len 30 |
| compact-dmtp5 | chat_code_bal | 64 (length) | 8/64 · 8/64 | 8/64 · 8/64 | prompt_len 36 |
| compact-dmtp5 | dsa_2500_needle | 49 (stop) | 10/43 · 12/43 | 10/43 · 12/43 | prompt_len 2469 |
| ultra | raw_france | 32 (length) | 14/32 · 20/32 | 14/32 · 20/32 | prompt_len 6 |
| ultra | chat_australia | 21 (stop) | 20/20 · 20/20 | 20/20 · 20/20 | prompt_len 27 |
| ultra | chat_time_math | 64 (length) | 64/64 · 64/64 | 64/64 · 64/64 | prompt_len 30 |
| ultra | chat_code_bal | 64 (length) | 55/64 · 55/64 | 41/64 · 63/64 | prompt_len 36 |
| ultra | dsa_2500_needle | 44 (stop) | 43/43 · 43/43 | 33/43 · 42/43 | prompt_len 2469 |
| ultra-dmtp5 | raw_france | 32 (length) | 14/32 · 20/32 | 14/32 · 20/32 | prompt_len 6 |
| ultra-dmtp5 | chat_australia | 21 (stop) | 20/20 · 20/20 | 20/20 · 20/20 | prompt_len 27 |
| ultra-dmtp5 | chat_time_math | 64 (length) | 64/64 · 64/64 | 64/64 · 64/64 | prompt_len 30 |
| ultra-dmtp5 | chat_code_bal | 64 (length) | 55/64 · 55/64 | 41/64 · 63/64 | prompt_len 36 |
| ultra-dmtp5 | dsa_2500_needle | 44 (stop) | 43/43 · 43/43 | 33/43 · 42/43 | prompt_len 2469 |
| compact-dmtp5-spec1 | raw_france | 32 (length) | 2/32 · 5/32 | 2/32 · 5/32 | prompt_len 6 |
| compact-dmtp5-spec1 | chat_australia | 26 (stop) | 3/20 · 7/20 | 3/20 · 7/20 | prompt_len 27 |
| compact-dmtp5-spec1 | chat_time_math | 64 (length) | 2/64 · 2/64 | 2/64 · 2/64 | prompt_len 30 |
| compact-dmtp5-spec1 | chat_code_bal | 64 (length) | 8/64 · 8/64 | 8/64 · 8/64 | prompt_len 36 |
| compact-dmtp5-spec1 | dsa_2500_needle | 49 (stop) | 10/43 · 12/43 | 10/43 · 12/43 | prompt_len 2469 |
| ultra-dmtp5-spec1 | raw_france | 32 (length) | 14/32 · 20/32 | 14/32 · 20/32 | prompt_len 6 |
| ultra-dmtp5-spec1 | chat_australia | 21 (stop) | 20/20 · 20/20 | 20/20 · 20/20 | prompt_len 27 |
| ultra-dmtp5-spec1 | chat_time_math | 64 (length) | 64/64 · 64/64 | 64/64 · 64/64 | prompt_len 30 |
| ultra-dmtp5-spec1 | chat_code_bal | 64 (length) | 55/64 · 55/64 | 41/64 · 63/64 | prompt_len 36 |
| ultra-dmtp5-spec1 | dsa_2500_needle | 44 (stop) | 43/43 · 43/43 | 33/43 · 42/43 | prompt_len 2469 |
| compact-spec1 | raw_france | 32 (length) | 2/32 · 5/32 | 2/32 · 5/32 | prompt_len 6 |
| compact-spec1 | chat_australia | 26 (stop) | 3/20 · 7/20 | 3/20 · 7/20 | prompt_len 27 |
| compact-spec1 | chat_time_math | 64 (length) | 2/64 · 2/64 | 2/64 · 2/64 | prompt_len 30 |
| compact-spec1 | chat_code_bal | 64 (length) | 8/64 · 8/64 | 8/64 · 8/64 | prompt_len 36 |
| compact-spec1 | dsa_2500_needle | 49 (stop) | 10/43 · 12/43 | 10/43 · 12/43 | prompt_len 2469 |
| compact-cpu7-full | raw_france | 32 (length) | 2/32 · 4/32 | 2/32 · 4/32 | prompt_len 6 |
| compact-cpu7-full | chat_australia | 26 (stop) | 3/20 · 7/20 | 3/20 · 7/20 | prompt_len 27 |
| compact-cpu7-full | chat_time_math | 64 (length) | 2/64 · 2/64 | 2/64 · 2/64 | prompt_len 30 |
| compact-cpu7-full | chat_code_bal | 64 (length) | 8/64 · 8/64 | 8/64 · 8/64 | prompt_len 36 |
| compact-cpu7-full | dsa_2500_needle | 49 (stop) | 10/43 · 12/43 | 10/43 · 12/43 | prompt_len 2469 |
| ultra-cpu7 | raw_france | 32 (length) | 14/32 · 20/32 | 14/32 · 20/32 | prompt_len 6 |
| ultra-cpu7 | chat_australia | 21 (stop) | 20/20 · 20/20 | 20/20 · 20/20 | prompt_len 27 |
| ultra-cpu7 | chat_time_math | 64 (length) | 64/64 · 64/64 | 64/64 · 64/64 | prompt_len 30 |
| ultra-cpu7 | chat_code_bal | 64 (length) | 41/64 · 54/64 | 64/64 · 64/64 | prompt_len 36 |
| ultra-cpu7 | dsa_2500_needle | 44 (stop) | 33/43 · 42/43 | 43/43 · 43/43 | prompt_len 2469 |

compact: drafter on vs off greedy token-identical on 5/5 parity prompts

ultra: drafter on vs off greedy token-identical on 5/5 parity prompts

### Temperatures / clocks (GPU0 = engine card, GPU1 = idle second card; hwmon, 2 s samples while the engine ran)

| Config | GPU0 temp C max / mean | GPU0 gpc MHz med | GPU0 mem MHz med | GPU0 power W mean | GPU1 temp C max | VRAM after load (nvidia-smi) |
|---|---|---|---|---|---|---|
| compact | 70 / 67 | 1835 | 5508 | 204 | 55 | 0, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 10784 MiB, 11264 MiB, 63 ; 1, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 0 MiB, 11264 MiB, 56 |
| compact-dmtp5 | 76 / 72 | 1835 | 5508 | 204 | 48 | 0, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 11020 MiB, 11264 MiB, 61 ; 1, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 0 MiB, 11264 MiB, 35 |
| ultra | 77 / 73 | 1835 | 5508 | 204 | 51 | 0, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 10784 MiB, 11264 MiB, 66 ; 1, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 0 MiB, 11264 MiB, 49 |
| ultra-dmtp5 | 77 / 73 | 1835 | 5508 | 203 | 51 | 0, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 11020 MiB, 11264 MiB, 67 ; 1, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 0 MiB, 11264 MiB, 50 |
| compact-dmtp5-spec1 | 77 / 74 | 1860 | 5508 | 196 | 54 | 0, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 11020 MiB, 11264 MiB, 70 ; 1, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 0 MiB, 11264 MiB, 54 |
| ultra-dmtp5-spec1 | 74 / 69 | 1860 | 5508 | 194 | 50 | 0, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 11020 MiB, 11264 MiB, 67 ; 1, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 0 MiB, 11264 MiB, 50 |
| compact-spec1 | 70 / 66 | 1860 | 5508 | 189 | 37 | 0, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 10984 MiB, 11264 MiB, 62 ; 1, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 0 MiB, 11264 MiB, 37 |
| compact-cpu7 | 69 / 66 | 1835 | 5508 | 209 | 42 | 0, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 10814 MiB, 11264 MiB, 60 ; 1, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 0 MiB, 11264 MiB, 42 |
| compact-cpu7-full | 70 / 67 | 1822 | 5508 | 212 | 52 | 0, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 10814 MiB, 11264 MiB, 63 ; 1, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 0 MiB, 11264 MiB, 52 |
| ultra-cpu7 | 68 / 65 | 1809 | 5508 | 199 | 36 | 0, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 10814 MiB, 11264 MiB, 60 ; 1, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 0 MiB, 11264 MiB, 36 |
| compact-cpu4 | 66 / 64 | 1936 | 5508 | 208 | 35 | 0, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 10814 MiB, 11264 MiB, 61 ; 1, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 0 MiB, 11264 MiB, 35 |
| compact-cpu6 | 65 / 64 | 1936 | 5508 | 205 | 35 | 0, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 10814 MiB, 11264 MiB, 60 ; 1, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 0 MiB, 11264 MiB, 35 |
| compact-cpu8 | 66 / 64 | 1936 | 5508 | 209 | 35 | 0, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 10814 MiB, 11264 MiB, 61 ; 1, NVIDIA GeForce GTX 1080 Ti, 580.178.04, 0 MiB, 11264 MiB, 35 |
