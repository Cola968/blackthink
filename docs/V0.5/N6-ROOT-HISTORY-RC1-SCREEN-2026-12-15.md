# N6 completed-iteration Root History on RC1 (2026-12-15)

## Result and decision

The isolated Root History candidate reduced the fixed-node gross count from **24/504 to 22/504** at the 25k node ceiling. It changed 46 bestmoves: 4 former gross errors became non-gross and 2 new gross errors appeared. The discordant result is 4:2 (exact two-sided McNemar p=0.6875); mean Stockfish loss changed by only −0.377 cp, from 31.891 to 31.514 cp. This is a weak diagnostic direction, **not a statistically established improvement**. The official ≤8/504 target remains failed by a wide margin. Do not promote, open holdout, or claim strength gain from this result.

The category change also does not support the stated quiet-defence target: Quiet Defence remained 7/84. Convert improved 7→5 and Tactics 1→0; Strategy regressed 1→2. No time-based strength or practical-play test was run.

## Method

- Control source: Claude RC1 source commit `ce2c46a22b145a1c72c045e2d48e13d146b188cf`; candidate changed only `src/search.cpp` with the existing ChatGPT completed-iteration root-history hint. The hint ranks prior-iteration reduced quiet fail-lows within 60 cp of alpha higher in the next iteration; it does not change score, pruning, node cap, or evaluation.
- Both builds used LLVM-MinGW `clang++`, C++20, `-O2 -DNDEBUG -pthread -static`, one build process at a time.
- Control binary SHA-256 `f5279ee346885f68059adec501cf76eecbf80024b2733f3ce31ff90dc7ae08e1`; candidate binary SHA-256 `27093c643c1897661364d8720dcd3c952d7306befd5ac62bdda9c9a032a53eea`.
- Network SHA-256 `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`; 504 suite SHA-256 `a5cf5878d24c7022cad6be3ce2b9b290a29238755ebff1926cb5c3e640f7df76`; common Stockfish SHA-256 `45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0`.
- One thread, Hash 128 MB, Move Overhead 0, OwnBook=false, explicit EvalFile with hidden-512 load confirmation. `go nodes 25000`, one engine process at a time, low process priority.
- The compiled control reproduced the accepted RC1 control move on **all 504** positions. Candidate bestmoves were judged only where they changed (46 forced moves at 500k nodes) with the same Stockfish build; all unchanged rows reused the identical RC1 baseline judge result.
- All 1008 Blackthink searches and 46 changed-move judgments completed; no timeouts. This is a fixed-node ceiling screen, not an equal-time benchmark.

## Error counts by category

| Category | Control | Root History |
|---|---:|---:|
| Convert | 7/84 | 5/84 |
| King | 4/84 | 4/84 |
| Draw Defence | 4/84 | 4/84 |
| Quiet Defence | 7/84 | 7/84 |
| Strategy | 1/84 | 2/84 |
| Tactics | 1/84 | 0/84 |

Gross cases rescued: indices 180, 211, 295, 361. New gross cases: 20, 243. Mean loss −0.377 cp is small relative to the 504-position distribution and is not an Elo estimate.

## Artifacts

- Source snapshot and candidate are local under `_n6-acceptance/root-history-rc1-src/` and `_n6-acceptance/root-history-rc1-candidate/`; candidate `search.cpp` SHA-256 `78e922869f37652188805c1de8443a625f993f1d276d158c61c11aefe5252298`.
- Screen JSONL: `_n6-acceptance/root-history-rc1-25k.jsonl`, SHA-256 `6c45620ddc603823b2a93ddb84a9fe5ba05a52343eadd5bac04a1243323cb4ec`.
- Forced-judge JSONL: `_n6-acceptance/root-history-rc1-25k-stockfish.jsonl`, SHA-256 `1c9563334765ef43d5be6428a4b96351e972889249dfb6af12b0e36fd292d828`.
- Runner: `_n6-acceptance/root_history_rc1_screen.py`, SHA-256 `a2ecbc19a22ebd841592b480f3fca8079a99bdd559e4eadddfadaf77d9b269e86`; judge: `_n6-acceptance/judge_root_history_rc1_screen.py`, SHA-256 `f8a1182a9de4f9cd8c9bfd5892086cdb30f43afb77628685e3f80d006cebb2e3`.
- The reusable `bad_capture_order` screen was separately rejected in `N6-BADCAPTORDER2-RC1-SCREEN-2026-12-15.md`.

No engine release artifact, H512 network, main branch, holdout, production configuration or live service was changed. No SPRT was started. CPU was returned to Claude at 09:42 Europe/Berlin.