# Match iteration speed — independent research candidate

Base faa6f79c5b625c73becbf55ee1353d65068af20b. Existing live N4 match untouched.

The Python runner already uses warm engines. PositionAdjudicator replaces
repeated historical replay in non-terminal positions with an exact public
board-state tuple (piece bitboards, colour, turn, clean castling rights, legal EP).
At three occurrences/100 halfmoves or terminal positions it calls the existing
reference adjudication; no claim_draw=True, no evaluation-based adjudication.
Decision model, opening order, clocks and JSONL state contract unchanged.

Tests: 7/7 passed, including 30 deterministic random game replays, prospective vs
actual repetition, 50/75 move thresholds, mate/patt/material, pinned EP,
opening dedup and PGN paired audit. Isolated adjudication loop, 100 games/15,641
positions, five AB/BA samples: median 0.26846s old vs 0.16514s new (1.63x).
This is only the Python position-check loop, NOT match throughput.

Fastchess pilot (not installed or executed here): tools/fastchess_plan.py.
The CLI is based on the upstream documented flags; accepts an externally
installed match runner, never imports external engine code. Freeze exact
runner, binaries, networks and PGN book. Optional selection on a frozen own
teacher using white-perspective |score| 70–130cp; held-out books and balanced
control are required. No score draw/resign, no tablebases, no auto promotion.
PGN audit rejects rule differences, incomplete pairs, illegal moves, and
non-rule terminations. Actual fastchess parity, clock handling, rule timing,
engine loading and measured throughput remain owner-local gates.

Example after the N4 run, owner-local quiet and reserved resources only:
  python tools/fastchess_plan.py prepare --runner <fastchess.exe> --candidate <cand.exe> --baseline <base.exe> --net <N4.bnn> --openings <own-heldout.txt> --out <new-pilot-dir> --exclusive-resources
  python tools/fastchess_plan.py run-pilot <new-pilot-dir>/plan.json --exclusive-resources
  python tools/fastchess_plan.py audit <new-pilot-dir>/plan.json

Do not change bounds or reuse evidence mid-SPRT. New networks: short fixed-node
sanity diagnostic may be used, but not as a proof of strength. STC and LTC
are separately preregistered; use longer confirmation for new networks, time
management, depth-sensitive pruning and any ambiguous patch. Never replace
the existing runner until matched real-game parity and throughput are measured.
UHO effects on pair variance/information require measurement; draw pairs are
not inherently "zero information". External calibration at confirmed milestones.

GPU note: current nnue_train.py already uploads the raw 32-byte arrays to
device once and already uses embedding_bag. Do not replace it with an unmeasured
CPU-to-GPU streaming pipeline. Profile decoding, embedding, optimizer and
validation on the RTX 4070; compare fixed-batch identical seed/order/resume.
Preserve existing QAT/export semantics. Micro-TC SPSA must be confirmed at
longer clocks; do not tune time management exclusively at micro-TC.

## Additional end-to-end parity

Six real engine games (three opening pairs, own N3 network, 100 nodes per
move, one concurrent pair) with existing vs optimized Python runner:
byte-identical state JSONL, including PGNs, pair scores and termination.
No forfeits. Diagnostic only, not a strength match.

## Coordination with active workers

All below are isolated candidate branches, with no main/production changes.

- `research/n4-deferred-accumulator` at 5256861: ready for actual N4 build,
  full A1/A2 correctness, 5700X NPS/strength acceptance.
- `research/native-packed-spool` at 1e32288: raw native spool encoder,
  byte parity passed; integrate only after global D1–D6 and real throughput.
- `research/n4-gpu-iteration` at b9f754e: CUDA permutation and fused optimizer
  separate opt-in arms; no torch/CUDA here, owner smoke and quantization required.
- `research/tt-cluster-prefetch` at 2820bc2: single-thread TT cluster and
  optional prefetch; collision/unit and prefetch parity passed. Prefetch stays off.

Do not combine all branches. Freeze accepted N4 first. Owner Codex tests the
new runner against the same matched book and inputs, then Lazy NNUE; subsequent
hardware/GPU/data candidates one at a time. Claude retains responsibility for
Quiescence pruning, CorrHist and MovePicker on his active chain. No overlapping
SPRTs, generator or bot on the owner CPU. Existing PGO and SPSA infrastructure
should be re-used and measured rather than duplicated. No automatic promotion.
