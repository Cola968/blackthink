# A11W promotion evidence audit

**Reviewed:** 2026-12-19 13:07 Europe/Berlin  
**Source:** `claude/n51-night` coordination log and existing issue #48 evidence.  
**Conclusion:** A11W is provisional; current evidence does not establish an uncontended independent STC advantage over A10W+Singular.

## What was measured

The available records are summary-level; no raw PGNs or pair logs were found in the accessible workspace to recalculate these statistics. I have kept unreported fields unknown rather than deriving them from another run.

- Fixed-node A11W vs A10W: H1 at 349 pairs, +22.4 Elo [ +5.5,+39.5 ], LLR +2.99. The coordination record does not give a W/D/L tally for this run. A separate replay is reported at 356 pairs, +24.4 Elo [ +7.6,+41.3 ], zero forfeits, but its raw result file is unavailable here; the pair-count and result provenance cannot be reconciled independently.
- Time control: STC 3+0.03, 300 pairs; W/D/L 145/329/126, +11.0 Elo [ −8.0,+30.1 ], LLR +0.56; one baseline-side forfeit. This is **INCONCLUSIVE**, not a pass against A10W.
- The match logs place A11W fixed-node/STC windows over contemporaneous CorrHist2/3/3m runs. Exact same-worker CPU overlap cannot be reconstructed from current evidence, but time-window overlap is documented; treat these results as potentially contaminated for independent strength confirmation.
- Current orchestrator state labels A11W `PROMOTED-PROVISIONAL` / internal confirmation full, which overstates the externally reviewable STC evidence. That promotion label is an internal policy outcome, not proof of a clean STC H1.
- Generation 11 A11F is already running from the recorded A10W teacher and p16 initialization recipe. Do not disturb it. The global champion pointer's A11W value can still affect later teacher selection; Claude was asked to keep A11W from silently becoming Gen12's teacher until the clean confirmation is complete.

## Decision and requested control

Keep A10W + Singular=1 as the frozen v0.6 release reference until a pre-registered, uncontended A11W-vs-A10W+Singular=1 comparison reaches its decision boundary. If the clean test is inconclusive, retain A10W and mark A11W provisional. Do not alter A11F or any active process to enforce this; the orchestrator owner must apply the stage-boundary policy.

## Requested CPU windows

The append-only request asks for no more than two total compile/test threads and no GPU training:
1. 40 min Windows/Linux CMake build smoke (`BUILD_TESTING=OFF/ON`; Linux only if a real toolchain is available).
2. 45 min CTest/UCI/rules/time regression.
3. 30 min serial one-thread fixed-node NPS comparison.
4. 60 min exclusive `cpu_tc`, concurrency one, paired A10W+Singular=1 vs A11W+Singular=1.

As of this report, no new ACK/window grant has been appended; no Codex build, match or benchmark has started.
