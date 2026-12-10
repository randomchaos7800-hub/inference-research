# Chinook main (311235f, includes merged PR #29) on ISTA-DASLab Qwen4-35B-A3B GSQ-RCO Q2_K_XL, 2x GTX 1080 Ti (sm_61), 2026-12-10 midday

Follow-up to the morning v0.9.2 run, for Chinook issue #4.

## Setup
- Source: `git fetch origin main` in the Chinook source tree, checked out `origin/main` = `311235f837909261063128d154cdb4dcff890ca6`, "feat(cli,loader,runtime): honor --spec-type none / --fnfl-spec-d 0 and log load-time format conversions (#29)". Parent is 13efd75 (v0.9.3).
- Build: new dir `build-chinook-cuda-main`, same cmake line as 093 (CUDA 12.9, arch 61, gcc-14, Release, `-DFNFL_MODEL=qwen4`, Unix Makefiles). Build OK.
- `fnfl-adaptive-test`: `1666 pass, 0 fail`. `fnfl-safety state-blob-test`: `PASS 0 failure(s)`.
- Same model and flags as the morning run: `Qwen4-35B-A3B-GSQ-RCO-Q2_K_XL-00001-of-00002.gguf` (+ the BF16 n-gram file 2 of 2), `-c 32768 -np 1 -t 7`, `CHINOOK_HOST_RESERVE_MIB=1024`, namespace launcher, production nvidia_rs left loaded, temperature 0, seed 1, raw `/completion`, `cache_prompt:false`, `return_tokens:true`, 128 generated tokens. "short" = 11 tokens, "long" = 4401 tokens (same synthetic 111-section prompt).
- Window: 11:55 to 12:01 PST on 2026-12-10. Each run starts from a fresh server process (each config is a separate load, ~40 s).
- Max card temperature over all runs: 70 C (limit 85). No Xid in dmesg, no wedge, no reboot, 0 `error word`, 0 `err_all_nan`, 0 HTTP 500, no non-200 responses in any config.

Configs (each a fresh server):
| Tag | Flags beyond the base | Requests |
|---|---|---|
| A | default (MTP on) | 3 short, 6 long |
| B | `--spec-type none` | 3 short, 3 long |
| C | `--spec-type none --fnfl-deterministic` | 3 short, 6 long |
| Adet | `--fnfl-deterministic` (MTP on) | 3 short, 3 long |
| D | `--fnfl-spec-d 0` | 1 short |

## 1. CHINOOK_PLAN and what PR #29 changed

| | A (default) | B (`--spec-type none`) | C (none + deterministic) | Adet | D (`--fnfl-spec-d 0`) |
|---|---|---|---|---|---|
| spec_d | `2 (auto)` | `0 (off)` | `0 (off)` | `2 (auto)` | `0 (off)` |
| adaptive_d | `on (auto)` | `off` | `off` | `on (auto)` | `off` |
| lookup | `6 (auto)` | `0 (explicit)` | `0 (explicit)` | `6 (auto)` | `0 (explicit)` |
| md | `bundled/none` | `off` | `off` | `bundled/none` | `off` |
| draft ran | yes (draft_n 95-106) | no (draft_n absent) | no | yes | no |

**`spec_d=0 (off)` is confirmed for B, C and D.** This fixes what the morning report flagged (v0.9.2 still showed `spec_d=2` with `--spec-type none`). `--fnfl-spec-d 0` gives the same plan as `--spec-type none`. Verbatim plan line for B:
`CHINOOK_PLAN: gpus=2 [0:NVIDIA GeForce GTX 1080 Ti 10.9GiB,1:NVIDIA GeForce GTX 1080 Ti 10.9GiB] arch=qwen4exp ftype=Q2_K - Medium size=51.6GiB engine=core cached-TP spec_d=0 (off) adaptive_d=off lookup=0 (explicit) host_embd=off md=off mmproj=none draft_subset=~/engines/chinook/models/draft-vocab-qwen3.8-flash-next.txt (default) single_resident=n/a resident_tp=off (auto) est=11.16/11.16GiB of 10.9/10.9GiB host_avail=45288MiB host_need=24008MiB host_reserve=1024MiB autoconfig=on`

Verbatim plan line for A: `... cached-TP spec_d=2 (auto) adaptive_d=on (auto) lookup=6 (auto) host_embd=off md=bundled/none mmproj=none ...` (rest identical).

Under B/C/D the log has no `FNFL adaptive:` lines and every `FNFL request:` line reads `steps 128 (bootstrap 1, speculative 0, generate 127) ... tokens a speculative step 0.000; accepted drafts a speculative step 0.000`. So drafting really is off, not only reported off.

## 2. Load conversion lines (verbatim, identical in all five configs)

```
FNFL: load conversions (target): F32 -> BF16 (80 tensors), BF16 -> Q8_0 (21 tensors), Q8_0 -> BF16 (240 tensors), BF16 -> F32 (1 tensor), IQ1_S -> Q8_0 (3 tensors), IQ2_XXS -> Q8_0 (3 tensors), IQ2_XS -> Q8_0 (3 tensors), IQ2_S -> Q8_0 (6 tensors), IQ3_XXS -> Q8_0 (3 tensors)
FNFL: load conversions (draft blk.40): Q4_K -> Q8_0 (19 tensors)
FNFL: MTP draft routed experts: Q8_0 (Q4_K -> Q8_0 at load); packed 408.0 / 408.0 MiB on cards 0 / 1 (Q8_0: 408.0 / 408.0 MiB, +0.0 MiB a card); weights 8.787 / 8.785 GiB a card
```
This closes issue 1 of the morning report: the MTP Q4_K to Q8_0 and the IQ1/IQ2/IQ3 to Q8_0 conversions are now printed. The IQ counts match the morning's indirect reading (IQ1_S in 3 tensors, i.e. the one IQ1_S layer's gate/up/down; IQ2_XXS, IQ2_XS, IQ2_S, IQ3_XXS down projections). Points worth noting:
- The "draft blk.40" and "MTP draft routed experts" lines are also printed with `--spec-type none` / `--fnfl-spec-d 0`: the draft weights are still converted and packed (408 MiB a card) even though the plan says `md=off` and nothing uses them. VRAM is therefore not reduced by turning drafting off (see section 3).
- The line with `PLE table` conversion from the morning run is unchanged and not repeated here. The "(target)" line lists BF16 -> Q8_0 (21 tensors) and F32 -> BF16 (80) etc., which are the non-PLE conversions.
- C and Adet also print `FNFL: deterministic mode (--fnfl-deterministic): GPU-only expert misses (split_fixed=1, prompt_cpu_share=0), lone joint router`.

## 3. Throughput, VRAM, acceptance (2 cards)

Decode / prefill in tok/s per request, in request order. First request after a fresh load includes warm-up.

| | decode short | decode long (4401 ctx) | prefill long (4401 tok) | prefill short |
|---|---|---|---|---|
| A default | 89.1 / 88.2 / 89.6 | 79.6 / 86.6 / 88.8 / 87.9 / 86.6 / 84.0 | 832 / 1044 / 1072 / 1050 / 1040 / 1061 | 97 / 92 / 110 |
| B none | 34.5 / 51.6 / 54.1 | 33.6 / 48.0 / 51.8 | 870 / 1066 / 1068 | 26 / 95 / 107 |
| C none + det | 62.1 / 63.3 / 63.2 | 58.7 / 59.5 / 59.6 / 59.6 / 59.7 / 59.6 | 850 / 1062 / 1048 / 1061 / 1074 / 1049 | 99 / 111 / 112 |
| Adet MTP + det | 89.7 / 92.1 / 92.1 | 90.3 / 93.1 / 93.2 | 820 / 1044 / 1046 | 98 / 111 / 111 |
| D spec-d 0 (1 req) | 46.1 | - | - | 52 |

Draft acceptance (server `draft_n` / accepted):
| | short | long |
|---|---|---|
| A | 74 of 106 drafted accepted (70%), 3 of 3 | 79 of 97 (81%) in 5 of 6; 79 of 95 in the sixth |
| Adet | 74 of 106 (70%), 3 of 3 | 81 of 92 (88%), 3 of 3 |
| B, C, D | no drafting | no drafting |

(Server fields are `draft_n=97 acc=79` etc.)

- MTP gain at steady state: A vs C (same work, both repeatable) is 1.4x short (89 vs 63) and 1.46x long (87 vs 59.6). Deterministic MTP (Adet) is as fast or faster than A (92 short, 93 long).
- `--fnfl-deterministic` without MTP (C, 63 / 59.6) is faster than plain `--spec-type none` (B, 52-54 / 48-52): B uses the auto CPU/GPU expert split, C uses GPU-only misses. B's first request after load is slow (34 tok/s) in both prompts.
- Prefill is unchanged by any of these flags (about 1050 tok/s on 4401 tokens after the first request, 830-870 on the first).

VRAM per card, max over run (MiB, card 0 / card 1):
| A | B | C | Adet | D |
|---|---|---|---|---|
| 10516 / 10514 | 10518 / 10512 | 10518 / 10512 | 10516 / 10514 | 10402 / 10398 (only 1 short request, so the expert cache filled less) |

Max temperature (C, card 0 / card 1): A 57 / 69, B 64 / 66, C 70 / 69, Adet 65 / 66, D 61 / 62. Max power 300 W.

## 4. Determinism and the bit-exactness claim

Distinct generated texts equal distinct token-id sequences in every case (the md5 of content and of the token-id list split the same way). `return_tokens` ids compared; "first diff" is the 0-based token index of the first differing id among the 128.

| Config | short: requests / distinct | long: requests / distinct |
|---|---|---|
| A default | 3 / 1 (`d829085099`) | 6 / 1 (`7ef4cce94c`) |
| B `--spec-type none` | 3 / **2** (`36db31d37e` on request 1, `d829085099` on 2 and 3) | 3 / **2** (`deb6c96f35` on request 1, `f5516fdfd6` on 2 and 3) |
| C none + deterministic | 3 / 1 (`d829085099`) | 6 / 1 (`f5516fdfd6`) |
| Adet MTP + deterministic | 3 / 1 (`d829085099`) | 3 / 1 (`f5516fdfd6`) |
| D `--fnfl-spec-d 0` (1 request) | `36db31d37e` | - |

Comparisons:
| Pair | short | long |
|---|---|---|
| C vs Adet (both deterministic, MTP off vs on) | **identical** (all 3 and 3) | **identical** (6 vs 3, all same token ids) |
| A vs B | equal to B's requests 2 and 3; B's request 1 differs from A at token 46 | A vs B req 1: first diff at 93; A vs B req 2/3: first diff at 102 |
| A vs C | identical | first diff at token 102 (A: `7ef4cce94c`, C: `f5516fdfd6`) |
| B vs C | B req 2/3 equal C; B req 1 differs at 46 | B req 2/3 equal C; B req 1 differs from them at 93 |
| B request 1 vs D (both fresh load, `--spec-type none` or `--fnfl-spec-d 0`, no det) | identical (`36db31d37e`) | - |

What this says:
1. **With `--fnfl-deterministic`, MTP on vs MTP off is bit-exact** on both prompts (token ids identical for 12 of 12 short and 9 of 9 long comparisons across C and Adet). That part of the upstream claim holds in this test.
2. **Without `--fnfl-deterministic`, it does not hold as stated.** A (MTP on, default) differs from the no-spec outputs on the long prompt from token 102 on (same continuation as C until then), and the no-spec default config B is itself not repeatable: in both prompts its first request after a fresh load took a different path (short from token 46, long from token 93) than its requests 2 and 3. A on the short prompt matched B's requests 2 and 3 and C.
3. A was fully repeatable within this session (3/3 short, 6/6 long identical), which differs from the morning v0.9.2 run where long gave 3 distinct texts in 3 requests. So the variance is real but not constant from session to session. This is a small sample (one session per config), so "A never varies" is not shown either; A's `7ef4cce94c` long text is the same text as one of the morning's long runs.
4. The pattern (first request after load differs; later requests settle on the deterministic answer) fits the auto expert split / cold expert cache, which `--fnfl-deterministic` removes. I did not isolate this further.
5. Quality: all outputs are coherent and the long output matches in meaning with the morning's (e.g. `The text consists of 111 sections, each containing a sentence with a section number, a fox number, a dog number, a budget item number, and a city number. The fox number ...`).

## 5. Checklist against the PR #29 description

| Claim | Result |
|---|---|
| `--spec-type none` honored | Yes: `spec_d=0 (off)`, `adaptive_d=off`, `lookup=0 (explicit)`, `md=off`, no drafting in request lines |
| `--fnfl-spec-d 0` honored | Yes, same plan; one short request, 128 tokens, 46 tok/s, `steps 128 (... speculative 0, generate 127)` |
| Explicit `FNFL: load conversions` lines (target and draft blk.N) | Yes, 2 lines, see section 2 |
| `draft_expert_line()` reports actual conversion | Yes: `Q8_0 (Q4_K -> Q8_0 at load)` (the morning's v0.9.2 line was `Q8_0 (the draft file's)`) |
| MTP on vs `--spec-type none` bit-exact | Only under `--fnfl-deterministic` (C == Adet). Not in the default config (A vs B/C differ on long at token 102; B itself varies between its first and later requests) |

## Issues seen
1. Bit-exactness claim needs the qualifier "with `--fnfl-deterministic`". Without it, a default no-spec server was not repeatable across its first vs later requests, and default MTP differs from deterministic no-spec on the long prompt.
2. With drafting off, the MTP draft weights are still converted and packed (408 MiB a card, `FNFL: load conversions (draft blk.40)` and `MTP draft routed experts` lines still print) while the plan says `md=off`. Not an error, but VRAM is not freed by `--spec-type none`, and the log can mislead.
3. No errors, no Xid, no HTTP 500, no wedge.
