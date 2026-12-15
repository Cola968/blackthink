# N6 BadCaptOrder=2 screen on RC1 (2026-12-15)

## Decision

**Reject BadCaptOrder=2 for the current H512 / N6-RC1 candidate.** The paired 25k-node screen changed 60/504 root moves but left the gross-error count at 24/504. Three gross cases were rescued and three new gross cases appeared. Mean judged loss changed from 31.89 cp to 31.91 cp. No holdout or SPRT was justified.

This does not meet the unchanged development gate of <=8/504. The confirmed H512-25M vs N5.1 result (+52.6 Elo, H1) remains attached to the original frozen H512 candidate; RC1's separate non-inferiority test is still INCONCLUSIVE.

## Frozen inputs and reproducibility

- Packaged RC1 engine: `blackthink.exe`, SHA-256 `d6420047815a9b7a54bc026bdc9d01882ac4a93e81d307e4a395a82157570f58`.
- H512-25M network: SHA-256 `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`; both arms explicitly set EvalFile and received the hidden-512 load confirmation.
- Development suite: 504 unique FENs, SHA-256 `a5cf5878d24c7022cad6be3ce2b9b290a29238755ebff1926cb5c3e640f7df76`.
- Common Stockfish judge: SHA-256 `45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0`.
- One thread, Hash 128 MB, Move Overhead 0, OwnBook=false.
- Same RC1 executable for both arms; only UCI option changed: BadCaptOrder=0 (control) vs 2 (candidate).
- 504 paired `go nodes 25000` searches per arm. The engine returns at completed iterations below the ceiling: median actual nodes were 19,242 (control) and 18,608 (candidate). This is a fixed-node ceiling screen, not an equal-time benchmark.
- Control reproduced the existing RC1 25k bestmove on all 504 FENs (0 mismatches). For all 60 changed candidate moves, a separate forced Stockfish search used 500,000 nodes; unchanged positions reused the exact RC1 judge rows.
- 1008 engine searches and all 60 forced candidate judgements completed with no timeout or illegal bestmove.

## Results

| Measure | RC1, BadCaptOrder=0 | RC1, BadCaptOrder=2 |
|---|---:|---:|
| Gross errors | 24/504 | 24/504 |
| Mean Stockfish loss | 31.89 cp | 31.91 cp |
| Bestmoves changed | — | 60/504 |
| Gross rescues / new gross errors | — | 3 / 3 |
| Median reported search NPS | 2.379M | 2.287M |

Rescued indices: 211, 312, 318. Newly gross indices: 110, 155, 182. Gross discordances are 3:3 (exact two-sided McNemar p=1.0). Reported NPS is fixed-node telemetry and does not establish a time-control speed change.

By category, gross counts (control -> candidate): Convert 7->7; King 4->5; Draw Defence 4->4; Quiet Defence 7->6; Strategy 1->1; Tactics 1->1. No category supports promotion.

## Relation to other candidate reports

- Completed-iteration Root History: at the published checkpoint, 173/504 screened, 16 bestmove changes, zero known gross rescues; its partial-root companion changed only one move and did not rescue a judged gross error. Neither is confirmed as a candidate.
- Reliability-weighted RFP variants: no bestmove changes in the TT-conflict arm; the quiet-history arm changed three moves without a gross rescue on the fresh judge. Reject as a path to the fixed-node quality gate.
- The independent branch's earlier BadCaptOrder=2 screen was suggestive under Stockfish 11 but statistically inconclusive and had unjudged cases. The present result uses the current shared judge and the packaged RC1/H512 pairing; it does not support adoption.
- The confirmed history-dependent TT mate issue and root halfmove>=100/no-PV issue are corrected in Claude's RC1 technical candidate and have targeted tests. RC1 itself remains below the quality gate: 24/504; its 400-pair strength result vs the reference build was -3.0 Elo [−16.8,+10.7], LLR −0.05, INCONCLUSIVE. No RC1 strength gain is claimed.

## Raw local artifacts

On W39, under `_n6-acceptance/`:

- `bad_capture_order_screen.py`, SHA-256 `59dd8033493e223fa89d257cd9b82d7523534b5492331561196d934610ffeb7d`
- `judge_bad_capture_order_screen.py`, SHA-256 `495c1e832c1c710cf1cdf222528eaedefcc85244b757bf3b53fb54d50887ff653`
- `bad-capture-order-rc1-25k.jsonl`, SHA-256 `3be0b379d3e57bc4d15c64dc9f88c4fccea2d1fdb6d7003db29484971ae5be6d`
- `bad-capture-order-rc1-25k-stockfish.jsonl`, SHA-256 `cbea21339d9e9e19e61353dd0b73b9267f29538eebcfa5d9d556e7e0a7e42615`

No engine source, binary, network, main branch, holdout, training data or live configuration changed. No SPRT was run. CPU returned to Claude at 09:29 Europe/Berlin.
