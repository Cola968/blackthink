# Blackthink V0.5 NNUE readiness and Lichess diagnostics

Date: 2026-12-07 (Europe/Berlin)

## Scope and status

- Selected release base: V0.4 SEEQ commit `8b3ed66a83bcc50960bb40589b2a62865c8a02c1`.
- Engine binary: `work/blackthink-publish/work/v04-acceptance/work/seeq/build-release/blackthink.exe`; SHA-256 `30bccc09ac45ccdd0620719dcb10754ad57aa75afdb523afc99adc0156dc6149`.
- No edits to `main`, Claude branches, or the selected engine source. NNUE source review/build copies, data runs, CUDA environment, and Lichess client patch are isolated under local `work/` paths.
- GPU training was not started.

## Reference pool from `codex/calibration`

Retrieved `docs/calibration/reference_pool.json` from branch head `b7978fc4381f367347351bd287ad3f7ff91ffe19`. It records CCRL Blitz 2m+1s ratings dated 2026-12-05:

| Engine | Rating ± error | Games | License | Source commit |
|---|---:|---:|---|---|
| Pulse 1.7.1 | 1510 ±22 | 765 | MIT | `739f160a40d95dcfbef9b04b3caae4888a560976` |
| BadChessEngine 0.4.4 | 1927 ±13 | 2512 | GPL-3.0 | `c52875e5b7411af30d77816a92ad4dc9a1a485ad` |
| Zugblitz 1.3.2 | 2182 ±18 | 957 | MIT | `c2d65b216e70553ff82a35bc0b8f9db30b4aa627` |
| Robocide 0.4 | 2180 ±16 | 1275 | GPL-3.0 | `b5caeca229e5a58a584a4ffd9ff058378a215453` |
| SpaceDog 0.97.7 | 2180 ±16 | 1412 | GPL-3.0 | `55f0b9ed190e9069377a121f8c741e94a4888e02` |
| Cinnamon 2.4 | 2324 ±16 | 1210 | LGPL-3.0 at tag | `87c87344bb626f6f7c1de809ee1dcc28fe68cb16` |

The local JSON marks the rating sources verified. This verifies the records, not local executable assets. The two downloaded assets in `work/calibration-ref-b7978fc4381f/bin` do not match the expected hashes in that JSON: Zugblitz SHA-256 `ca9a8a2d37126e996980a7a18385e6abcd19c13f01a12bd042c9f422b84d195f` vs expected `4abe403d5e24b76f00923a2893677ddb2bf07673ed9b8494aa2f00a11fed453c`; SpaceDog `d16c928e0793363dff9dd3741f9905d9d7b760417529ab557ebea432a6f9bd9b` vs expected `bf3c7eedca7ed3262ac0c403817d6743655ed6cee8511a72640de055ce527acd`. They are not approved reference binaries. The other four exact binaries are not present in the retrieved branch file. No Elo calibration was started.

## Independent review of Claude NNUE work packages 1–4

The source snapshot for Claude commit `7180a66d217ac9a6f166e8f8768cd4ecec737e8f` was independently reconstructed from GitHub contents; all 50 fetched file blobs matched the expected GitHub blob hashes. This is a verified source snapshot, not a local Git ref. Claude's progress report is reported evidence, not independent evidence.

The unmodified snapshot has two Windows portability blockers: `std::aligned_alloc` in `src/nnue.cpp` does not compile with the available Windows LLVM-MinGW UCRT toolchain, and CMake invokes hard-coded `python3`, which resolves to a broken WindowsApps alias here. In an isolated compatibility copy only, `_aligned_malloc/_aligned_free` and `FindPython3` replacements enabled a Windows Release build and CTest passed 6/6. Those compatibility changes are not in Claude's branch; WP1–4 should not be considered Windows-accepted until equivalent fixes are integrated and rerun. No code was changed on Claude's branch.

## CUDA/PyTorch preparation

Separate environment: `work/pytorch-v05-cu132`, Python 3.12.16, PyTorch `2.15.0+cu132`, CUDA runtime 13.2, NumPy 2.5.3, CMake 4.5.1, Ninja 1.13.2. Verification: `torch.cuda.is_available() == True`, device `NVIDIA GeForce RTX 4070`. `nvidia-smi` during validation: 12,282 MiB total, about 1,984 MiB used, 1% GPU utilization; PyTorch reported 11,646,533,632 bytes free. C: had about 37.9 GiB free. No training process was started; actual training throughput is unknown and intentionally unestimated.

Training contract reviewed from Claude's V0.5 documents: BT-A1, 768 inputs, hidden size 128, QA=255, QB=64, output scale 400, eight output buckets, BTNN v1. Datagen and trainer work packages remain separate gates. The 100-game, 2,000-node pilot is a useful smoke dataset but is not evidence that labels/positions meet a training quality target. Train only after rebase onto SEEQ, data schema approval, split/leakage checks, and explicit GPU-training approval.

## SEEQ self-play throughput

The existing parallel generator patch was applied only to a disposable local copy and tested against the exact selected SEEQ binary, using its full source commit above. Windows Job Objects accounted for the Python generator and engine descendants. One repetition, six games per cell, fixed seed, 8 random opening plies, at most 300 plies, 16 MiB hash, one engine search thread. The test harness verified identical per-game SHA-256 files across worker counts at each node budget. Values below are generated candidate positions before export filtering, not final trainable examples. This small pilot is throughput characterization, not a statistical performance benchmark.

### 2,000 Knoten

| Worker | Games/s | Kandidatenstellungen/s | CPU-Kapazität (16 LP) | Spitzen-Commit |
|---:|---:|---:|---:|---:|
| 1 | 1.663 | 46.56 | 6.4% | 39.6 MiB |
| 2 | 2.191 | 61.35 | 11.2% | 96.6 MiB |
| 4 | 2.837 | 79.44 | 18.7% | 170.2 MiB |
| 8 | 2.839 | 79.49 | 22.8% | 242.9 MiB |

### 10,000 Knoten

| Worker | Games/s | Kandidatenstellungen/s | CPU-Kapazität (16 LP) | Spitzen-Commit |
|---:|---:|---:|---:|---:|
| 1 | 0.394 | 14.37 | 6.5% | 39.7 MiB |
| 2 | 0.656 | 23.95 | 12.0% | 96.3 MiB |
| 4 | 0.897 | 32.74 | 19.4% | 169.7 MiB |
| 8 | 1.194 | 43.58 | 30.8% | 243.9 MiB |

### 50,000 Knoten

| Worker | Games/s | Kandidatenstellungen/s | CPU-Kapazität (16 LP) | Spitzen-Commit |
|---:|---:|---:|---:|---:|
| 1 | 0.075 | 2.84 | 6.3% | 39.4 MiB |
| 2 | 0.123 | 4.66 | 11.8% | 96.4 MiB |
| 4 | 0.221 | 8.35 | 24.1% | 169.6 MiB |
| 8 | 0.211 | 7.97 | 24.9% | 243.0 MiB |

Recommendation for the Ryzen 7 5700X: use 4 workers as the default. At 2k nodes, 8 workers yielded effectively no extra throughput over 4 but used about 73 MiB more peak commit. At 10k nodes, 8 workers were fastest (43.58 vs 32.74 candidate positions/s), if CPU headroom is available. At 50k nodes, 4 workers were faster than 8 in this run (8.35 vs 7.97 positions/s) with about 74 MiB less peak commit. Keep other compute workloads off during the measured run; no GPU load is needed for generation.

## Lichess connection

The bot authenticated successfully, and Lichess accepted the account connection, but `/api/stream/event` returned HTTP 429 with the server message that the endpoint is intended to be streamed. The original loop retried after one second; it has been patched locally to wait for the endpoint cooldown, honor `Retry-After`, increase fallback stream cooldown exponentially to at most 600 seconds, and emit local-only health heartbeats during cooldown so the client watchdog does not restart and repoll. A network-free mock verified numeric `Retry-After` parsing, the 60→120 second fallback, and local heartbeat timing; Python compile checks passed.

The first connected run exposed a Windows multiprocessing Named Pipe limitation inside the sandbox. A minimal `multiprocessing.Manager` reproduction failed in the sandbox and passed with regular elevated local execution. Process inspection then found three clients under the same BOT identity, explaining the repeated event-stream 429s. A read-only `/api/account/playing` check returned zero active games; only those three bot process trees were stopped. One corrected client was started at 21:47 local time and received one initial 429. It honored a 60-second cooldown; after the next allowed attempt there was no further 429 or read error for more than 60 seconds, and the foreground process remained alive. Exactly one lichess-bot client process was confirmed. The client is authenticated, connected, and awaiting challenges. Its PID is recorded for the local stop script. If more 429s occur, the process now honors `Retry-After`, uses 60→120→240→480→600 second backoff, and keeps only local watchdog heartbeats during cooldown; it sends no API calls during that wait.

## Artifacts

- Raw self-play metrics and per-cell logs: `benchmarks/v05-nnue-readiness-2026-12-07/throughput/`.
- Disposable generator and tests: `benchmarks/v05-nnue-readiness-2026-12-07/{nnue_data.py,test_nnue_data.py}`.
- CUDA environment: `work/pytorch-v05-cu132/`.
- Reference records: `benchmarks/v05-nnue-readiness-2026-12-07/reference_pool.json`.
- Local Lichess source patch: `work/lichess-bot/lib/lichess.py` and `work/lichess-bot/lib/lichess_bot.py`.
- The current `metrics.jsonl` SHA-256 is `41e516074e087d929b11f3d5a8bb718892bdb57153826a930112dded586b976e`.


## Lichess integration addendum

A real casual Blitz challenge was accepted and ended by checkmate; the existing bot session remained running after the game. The profile rendered normally in the browser, so the prior endless-loading symptom was not reproduced and its frontend cause is unconfirmed. Multiple competing bot processes and HTTP 429s were confirmed earlier as eventstream instability sources. PR #7 received an independently tested Windows follow-up (9/9 supervisor tests); it remains a draft and was not merged. See `LICHESS-VALIDATION.md` for evidence, scope, and remaining checks. No token data was recorded.

Live follow-up: after the server-directed 60-second eventstream cooldown, the same foreground client remained open for another 90 seconds without a new 429 or reconnect warning. This supports a stable reconnect; no HTTP status code was captured. The client was not restarted.

Lichess engine identity: V0.4 SEEQ source `8b3ed66a83bcc50960bb40589b2a62865c8a02c1`, binary SHA-256 `30bccc09ac45ccdd0620719dcb10754ad57aa75afdb523afc99adc0156dc6149` (recomputed locally).
