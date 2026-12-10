# N4 quality loop — 2026-12-10

Isolated from production, based on the rapid-iteration branch at b28a46a.
No changes to main, active N4 runs, training recipes, labels or engine
evaluation. No new Elo result. These are quality gates and diagnostics, not
claims of engine strength. The existing N4 evaluation takes priority.

## Teacher promotion

A forwarded SPRT summary or a hash-bound list of points alone is insufficient.
The rapid-cycle admission path now replays both complete PGNs for each pair,
uses the repository's corrected claim_draw=False adjudication, rejects
forfeits, inconsistent scores, mode/clock mismatches, illegal moves,
non-rule game terminations, reused/terminal openings, and explicitly enabled
book/tablebase options. The audit script is hash-bound in new plans.
Do not use this to rewrite old evidence. Missing PGNs mean no promotion.
The original frozen_match function's default mode remains available for
legacy diagnostics, but all rapid teacher admission/execution paths use
strict replay. Use the same binaries/networks, disabled Syzygy and disjoint
opening sets under the existing exclusive-resource policy.

Three real local smoke pairs (six games) passed independent replay; scores
were [1,0] in each pair. The test suite also rejects score/header/forfeit
and opening tampering.

## Own-game tactical holdout

tools/mine_tactical_regress.py enumerates legal moves and emits provable
missed mate-in-one, avoidable mate-in-one allowed, and optional mate-in-two
(up to eight pieces) cases with PGN/ply provenance. No teacher evaluation
labels. The scanner preserves game history and requires matching FEN
proofs for the relevant tactics. Cases belong only to evaluation.

Run on the 120 saved corrected N3 calibration games. No missed mate-in-one
or avoidable immediate opponent mate found. One missed mate-in-two:
game 80, Blackthink vs robocide (Blackthink black), 74...Qf7+ instead
of the unique 74...Qh6. Blackthink nevertheless won that game. The existing
N3 release found Qh6 on an independent fresh-position 50k-node regression
run (5881 nodes, mate +2). No reproducible current search bug or Elo gain
inferred. The exact case and provenance are under tests/regress/.

## Endgame conversion

tools/regress_conversion.py runs the frozen twelve KQKN positions at
equal fixed-node budgets against a deterministic local DTZ defensive
policy; the engine's SyzygyPath is empty and the mathematical tables are
used only by the external evaluator, never for training. A separate
oracle-vs-oracle control must win every starting position. Uses corrected
adjudication and records results and hashes. The narrow controlled
diagnostic is not an engine-strength comparison or general DTM oracle.

Measured with verified V11+N3 at 4,000 nodes per move:
0/12 wins (all draws); oracle control 12/12 wins.
This is a demonstrated conversion weakness, especially relevant to a
shallow self-play teacher. It is not proof of a draw-rule bug. Prior
negative geometry/rule50 patches remain off. Repeat on the accepted N4
network, without tablebases inside the engine. A larger set is needed
before generalizing.

Example after the local CPU is free, using your verified binary and net:
```sh
python tools/regress_conversion.py --engine /path/blackthink --net /path/N4.bnn --tables /path/syzygy --suite tests/regress/kqkn-conversion-fens.json --nodes 4000 --out conversion-n4-4k
```

## WDL calibration

```sh
python tools/calibrate_own_wdl.py --pack /path/frozen-pack --out wdl-calibration.json
```

Checks shard hashes, data identity, exact train/validation game separation,
known/unknown labels and known-game coverage. Fits an ordered logistic
W/D/L model on train; evaluates independent validation NLL versus
K=400 with its own train-fit draw margin. Synthetic K=180 and draw margin
90 were recovered within four centipawns. This is a diagnostic only;
ordered logistic K is not automatically equivalent to the trainer output
scale. No training SCALE or WDL blend is modified. If own WDL labels are
absent/insufficient, do not enable blending; report a blocker for this
experiment, not for the existing score-only training. Actual 25M pack
not available in this environment.

## Tests

8 new/existing tests passed locally (match evidence, WDL, tactical proof,
rapid-cycle regressions). Six actual smoke games replayed successfully.
N3 tactical regression 1/1; controlled KQKN 0/12 vs oracle 12/12.
No Windows, RTX 4070, N4 acceptance or new time-control SPRT claims.
