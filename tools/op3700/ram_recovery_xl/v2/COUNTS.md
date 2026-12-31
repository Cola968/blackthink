# Historical move-evidence census, read-only
Scope authorized by Opus #8252288305. No training, no label files, no native engine or local PC. G4 historical known-scope exclusions pinned to exactly 30,402,930 digests and 4,237 whole GIDs; current provisional TeacherXL source/reference paths do not alter this retrospective denominator. Those may be postfiltered in an explicitly separate census following final real-pack/test-delta clearance.

## Levels of evidence
* Original relevant games: unique GID in original V1, V2, M BTD files; expected 93,982 / 23,057 / 11,413. Audit verifies original BTD and original source ledger hashes from the previously independently pinned WDL audit.
* `searched`: full recorded search moves after prefix for those source games. Prefix moves are replayed but never considered search-label evidence.
* `aligned_completed_any`: preserved source ledger says completed move matched the played move, depth>0. Source generator parsed instrumented UCI receipt at creation (hidden768, actual played match, native bound), but raw per-query UCI is not present in the worker directory. This is verified ledger evidence, not independent replay of raw UCI telemetry.
* `ledger_aligned_completed_full_cp`: conservative candidate best-evidence subset: aligned, depth>0, native nodes>=nominal budget, cp non-null. No assumption for short, MAX_DEPTH127 or mate-only search; other aligned counts reported separately.
* `played_unproven_conservative`: all other searched moves, still legally played in recorded full history. If individual raw native proof is required, none of these logs alone establishes that stronger evidence criterion.
* `sharp`: side to move in check OR the recorded played move is a capture OR promotion. This is the move-level flag semantics, NOT the broader existence of any available capture/check move.
* `selected`: original generator value-candidate flag, only quiet noncapture, nonpromotion, not in check, halfmove<80, exact aligned depth>0 cp |x|<4000, n>=budget, mid/end; seeded sampling middle .55, high-|cp|>1000 .30; old digest not hit. `protected_rejected_old` marks otherwise qualifying sampled candidate at an old protected digest; no other positions assessed by this flag.
* `unheld_unprotected_*`: searched positions after exact current canonical digest membership and whole-GID exclusion, additionally excluding original protected_rejected. Not the delivery row count: still may include unselected, duplicate positions, source groups not included in draft, etc.
* `draft_exact_rows` and `retained_exact_rows`: exact 32-byte preserved draft V1/V2 and final M delivery rows matched to legal selected moves (including CP, STM, WDL, GID); final known/held mask applied. One exact row counted once. Draft rows are never included if not observed in the full selected move ledger.
* `games_possible_claim`: any optional threefold (current or prospective) or fifty-move claim during legal history, including opening prefix, using python-chess exact claims with safe prerequisite checks. It is not necessarily a wrong label or a losing-side claim. Separate retained/unheld game and mandatory terminal breakdowns included; V2/M claims independently matched to original ledger event ply sets.

Known limitations: no raw per-query UCI files, no extrapolated proof, no future held set integrated. This census concerns original relevant source games only, not all attempted games or all historical data. Unique GIDs, not IID positions.

## Running and recovery
```sh
B=/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/night
D=$B/teacherxl-historical-counts-20261231
OPENBLAS_NUM_THREADS=1 PYTHONPATH=/workspace/scratch/972cfbcc380e/blackthink-audit/.deps taskset -c 4 python -u "$D/counts.py" full > "$D/full-resume.log" 2>&1
```
Only resume after confirming original process/session terminal and no other overlapping CPU4 task. Atomic per-ledger checkpoints bind code SHA and ledger SHA; progress JSON refresh every 10 ledger indices. Existing ledger checkpoints retain original wall timings; aggregate elapsed for a resume is current process time only. Full summary is written only after exact target GID set equality.

Initial representative three-shard pilot: 440 games, 60,190 legal searched moves, 11.9 s after source indexing. It is a bounded cross-lineage code check, not a population estimate.
