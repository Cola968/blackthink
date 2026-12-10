# N4: stagnation diagnostics and validation gates

## Scope and evidence
Independent Linux review; no access to the user's running Windows jobs. The N4b
training and active test chains remain untouched. Baseline for the reporting patch:
codex/n4-supervisor-repair at bb5c47d40e5aa02ebd8dae6504361e83ea72b71f.
No new model or external training label is used.

### Fixed now
- The runner's empirical normal interval collapsed to zero width whenever all
  pair scores were equal, and clipped saturated estimates to artificial finite
  Elo boundaries. Reporting now uses a conservative bounded-score interval for
  fewer than 40 pairs or zero variance; score endpoints map to infinite Elo.
  Other intervals remain normal approximations with sample variance. Neither is
  a confidence sequence. LLR and ordered sequential verdict are unchanged.
- A separate read-only journal auditor checks strict pair types, range,
  uniqueness, result consistency, gaps, mixed adjudication/node settings and
  forfeits. It hashes the original bytes and never rewrites them. A legacy state
  loader remains unchanged; validate journal snapshots before resuming.
- The auditor reports a conservative fixed-horizon uncertainty bound and an
  approximate sample-size forecast only for a suitable observed variance.
  It cannot certify engine hashes or openings if not present in the journal;
  check the external run manifest separately.

### Actual journal evidence
| Match | Pairs | W/D/L | Observed Elo | Interpretation |
|---|---:|---|---:|---|
| QMateGuard pilot | 40 | 32/16/32 | 0.0 | All 40 pair scores exactly 1 point. No positive result. Fixed-horizon Hoeffding illustration: -159.6 to +159.6 Elo, not a sequential CI. |
| TT-eval hint holdout | 100 | 68/77/55 | +22.6 | No forfeits, LLR +0.58, inconclusive. Old normal estimate [-18.2,+64.1]. |

In the TT-eval holdout the observed sample pair-score variance was 0.09047.
For independent pairs with comparable variance, a fixed-sample two-sided 5%
test at 80% power would need roughly 13,717 pairs for 5 Elo, 3,431 for 10 Elo,
or 860 for 20 Elo. This is a planning approximation, not an SPRT requirement.
Repeated openings, changes in opponents, clocks, dependence and selection can
invalidate the approximation. Do not recruit this holdout again for tuning.

### Risk gates, ordered by near-term leverage
| Failure mode | Gate / corrective approach |
|---|---|
| False progress or regression lost in match noise | Freeze binaries, net hashes, openings, hardware, times/threads. Predeclare hypotheses, separate tuning and holdout. Use paired SPRT and LTC confirmation for major features. Keep technically invalid and saturated results separate. |
| Teacher ceiling/self-reinforcement | Keep N4b A/B with identical whole games, replay and optimizer budget. Measure 4k/40k/200k label agreement separately by phase and tactical instability; a deeper same-net reference is not independent truth. Use actual outcomes and own self-play for validation. |
| Selection bias in labels | The reported smoke filter removed 6.8% of selected rows above the contract domain. Report rejected proportion by phase, result and material count, verify identical selected rows in both arms and retain rare tactical/endgame samples in an independent evaluation set. Do not silently relax the numeric contract. |
| Data leakage/overfitting | Split entire games before replay, hold out opening families, test old versus new holdout and compare D1-D6, not just train loss. Check export and incremental NNUE parity. |
| Search/eval interaction | Single-feature A/B on N4; exact rule, mate, draw and incremental regressions; compose accepted features and repeat paired LTC. Compare depth-to-tactic and node budget, not NPS alone. |
| Tactical blunders, horizon, endgame | Preserve prior quality/safety regression tests. Collect actual losing FENs with clocks/PV/TT and classify reproducible wrong move vs genuine search limitation; validate low-material and rule-50 positions. Syzygy only where available/verified. |
| SMP and speed mirage | Measure single-thread and aggregate multi-thread nodes independently on idle hardware; at equal wall time test strength, check perft/TT races/NNUE parity. Do not oversubscribe 16 logical threads. |
| External rating saturation | The 2920.4 estimate has unbounded upper interval; do not treat as official CCRL or use it as precise N4 anchor. Qualify a stronger balanced opponent pool, same version/rules/time control, report uncertainty. |
| N5 complexity ceiling | A3 H256 vs A2 H256 at equal data/compute before H512. Only retain larger architecture if stronger at equal time, not just lower loss. |
| Windows/overnight interruptions | Keep static runtime smoke, exclusive resources, atomic journal/config hash checks, monitor actual job status and stop safely on fault. Never restart unknown processes or bypass thermal/resource gates. |

Existing quality and TT-eval work is separate; no claim that any speculative
candidate is promoted. The current patch prevents misleading reporting; it does
not itself increase Elo. No test schedules or user PC runs are changed.

### Additional teacher report protection
The N4 teacher pilot report now verifies the selection and label SHA-256 against both existing manifests, the expected ordered full set or explicit limited prefix, node budget, counts and unique IDs. Unknown, duplicated, reordered, incomplete or hash-mismatched labels fail rather than distort the metrics. The score domain audit counts original, teacher and shared exclusions by phase; large sign flips (>50 cp either way) are reported, as are mate rows. All-mate comparisons yield null rather than a divide-by-zero. This is report-only: no filters, source data or training recipes are changed. Manifests are required for new reports; this does not attest teacher strength or independent truth.

Verification: 21 unit tests collected, 20 passed, 1 optional engine kill/resume integration test skipped. Two real match journals passed read-only checks. Teacher report fixtures exercise duplicate/missing/reordered labels, tampering, domain bias and all-mate cases; production Windows datasets were not accessible.
