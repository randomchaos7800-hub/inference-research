# Starlink Max, 18 days, every 15 minutes (2026-12-08 to 2026-12-26)

Residential Starlink (Max plan from 2026-12-08 08:15 PT), router in bypass behind our own router. Logged from a wired Linux host with `starlink-baseline.sh`:

- every 15 min: 40 pings to 1.1.1.1, plus dish stats over the dish's local gRPC (PoP ping, drop rate, obstruction, state)
- every 30 min: download (4 parallel 50 MB) and upload (4 parallel 10 MB) against speed.cloudflare.com
- hourly: ping while the line is saturated by 4 parallel downloads ("ping under load")

Gap: the logger stopped 2026-12-11 13:45 to 12-13 17:00 (a script end date, not an outage). Dec 26 is morning only.

| | Result |
|---|---|
| Checks | 1,528 rows (1,526 with dish state CONNECTED; 2 rows the dish stats read failed) |
| Ping, median / p95 / p99 | 22.5 / 31.2 / 44.7 ms |
| Ping under full load, median / p95 | 22.2 / 30.6 ms (380 runs) |
| Packet loss | 60 of 1,526 checks had any loss; mean 0.17%; no check at 100% loss |
| Download, median / p10 / p90 / max | 240 / 116 / 338 / 459 Mbps (682 tests), 92.5% of tests at 100 Mbps or more |
| Download, evening 7-11 PM vs 2-6 AM | 168 vs 276 Mbps median |
| Upload, median | 40 Mbps |
| Obstruction (dish) | 0.8% |

For comparison, the old cable line measured from the same host on 2026-11-26: about 780 Mbps down, 100 up, 22 ms to 1.1.1.1 (one-off test, not a log). Cable wins on peak speed; Starlink matched it on latency and held it under load.

Reproduce: `python3 summarize.py starlink-baseline.tsv`. A 15-minute check can miss a short outage between checks.
