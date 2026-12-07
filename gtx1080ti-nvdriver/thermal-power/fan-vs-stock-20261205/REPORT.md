Bench GTX 1080 Ti, ambient 27.8 °C. Idle starts 44 °C (ours) and 46 °C (stock). Ours: nvidia_rs `5B97E60C2AC0AF2B66EAAD9`, `gp10x_fan_pmu=1`. Stock: `nvidia.ko` 580.178.04. Our `nvidia-smi` fan is `[N/A]`; fan % is hwmon `pwm1`/255. Stock fan % is `nvidia-smi`. Six HTTP 200 requests each.

| Phase | Ours °C, fan, SM | Stock °C, fan, SM |
|---|---|---|
| Idle | 44, 4%, 607 MHz, 25 W | 46→41, mean 43, 0%, 139 MHz, 10 W |
| Ramp 0–2 min | 52→62, mean 63, 4→24%, mean 19, ~1940 MHz | 44→58, mean 57, 0→28%, mean 15, ~1940 MHz |
| Sustained 2–6 min | 63–67, mean 65, 24–27%, mean 25, 1936 MHz, ~184 W | 57–62, mean 60, 27–28%, mean 27, ~1936 MHz, ~140 W |
| Cooldown | 65→46, 26→5%, mean 8, 607 MHz | 58→40, 28→0%, mean 7, 139 MHz |

| °C | Ours up | Ours down | Stock up | Stock down |
|---|---|---|---|---|
| 60 | 12% | 26% at 6 s | 18% | ended at 59 °C, 28% |

70 and 80 °C unreached.

Peaks: ours 67 °C, 26%, 1936 MHz, 203 W at 4.7 min. Stock 62 °C, 24%, 1936 MHz, 129 W at 1.4 min.

On the climb ours is behind once the fans move: 12% versus 18% at 60 °C. Stock holds 0% until ~55 °C; ours already idles near 4%. On cooldown both stay in the mid-20s into the mid-50s, then ours falls first: 16% at 50 °C against stock 24%, and ~5% at 46 °C while stock reaches 0% at 40 °C. Same SM clock, higher reported power. nvidia_rs is restored and the lock was released. CSVs: bench `~/nvdriver-logs/fan-vs-stock-20261205/` and `~/work/fan-vs-stock-20261205/`.
