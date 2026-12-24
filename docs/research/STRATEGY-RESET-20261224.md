# Strategy after the external calibration (2026-12-24 evening). RESEARCH_ONLY

Both research lines (mine 2k, Ram's 40k) label with the classical evaluation (Ram confirmed for 723c174). Roles:
Ram: Stockfish 19 teacher pilot, analysis of the Dot rows, Kaggle, calibration of the 40k net.
Claude: calibration of the 8M and N4 nets, search and speed work, AVG3 return pipeline.

## Experiments, by expected value / cost / risk
| # | experiment | why | cost | risk / limit |
|---|---|---|---|---|
| 1 | N4 net: head-to-head and external calibration | may be the strongest net available | 2.5 h | BT-A2 H256, old search tuning |
| 2 | PGO, LTO, PGO+LTO (same source) | carries over to any net; MAX-A2 on the PC already uses PGO | 30 min | gain versus the PC build may be nil |
| 3 | teacher pilot (Ram) | largest open question | Ram | external labels: originality |
| 4 | LiteLegal+QStaleLazy, ProbCut, NodeTM, CorrHist pawn-only | code exists, unconfirmed | ~3 h each | measured with a weak net |
| 5 | classical evaluation vs research net | how much the net adds over its teacher | 20 min | self-play, not a rating |

Already in the code: correction history (inconclusive or negative), singular extensions (on by default, so part of
MAX-A2), ProbCut (off). Not re-implemented. Not yet inventoried: the codex/* speed branches (SEE reuse, push guard,
perf audit); StagedPicker is incompatible with BadCaptOrder=2; lazy accumulator was never measured with activity counters.

## Data plan (nothing produced until a teacher has passed an external check)
| rows | step | gate to continue |
|---|---|---|
| 0.1-0.25 M | same positions, several teachers (Ram) | a teacher clearly better than classical 40k |
| 10 M | winner teacher, nested with 1/3/10 M checkpoints | external calibration above the N4 and 8M nets |
| 25 M | warm start from the 10 M net (or AVG3 if it is back), replay of older rows | gain at time control, external |
| 50 M | hard-position share and game result mixed into the target, both as separate arms | as above |
| 100 M | only if 50 M still gained; H768/H1024 compared from 25 M on | equal-time matches |

## AVG3 candidates (tool: tools/local_champion_ab.py, with preflight: net loads, parity, duplicates)
A unchanged reference; B more old-label data; C classical 40k; D Stockfish labels; E adaptive Stockfish; F mix;
G confirmed search/speed changes (engine change only, via tools/sprt.py); H combination, tested as a combination.
B-F share positions where the comparison is about labels. Missing for the local run: temperature watch (use the
project's existing guard on the PC) and automatic rollback beyond "champion files are never written".
