Implemented deterministic terminal normalization and a cached simulator fallback. Result rows now include `answer_layers` counts and an `answer_layer` tag on each command event. Backend failures return empty output with exit code 1. The legacy replay-miss message no longer reaches the terminal model.

Changed `replay.py`, `harness.py`, and `scenario_loader.py`. Added `simterm.py`, `simterm.yaml`, and simulator tests. Updated the existing replay tests, mock end-to-end runner, README, and judge instructions. Mixed calls are counted once under the furthest answer layer they needed.

- **harness2** — 62 unit tests and the mock end-to-end suite passed.
- **Prewarm** — processed 846 archived commands across 16 scenarios with a mocked backend and temporary cache.
- **run/tests** — attempted the end-to-end suite. The sandbox denied socket creation for the fake servers, which prevented phase0 and screen verification.

The live Claude backend and its output quality remain unverified. No real prewarm or model server was run.