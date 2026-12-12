# N5 WDL follow-up checks (order of the owner, 2026-12-12) — planned, NOT run

Trigger: only after (a) the search-SPRT chain has finished and (b) `n5-label-arms/armD/READY` exists, and before the final N5 net training. One after another, never next to
a time-based test. The running search chain and the Arm-D waiter stay untouched until then.

| # | Check | What is compared | Pass criterion / use |
|---|---|---|---|
| 1 | Eval-scale check (no games) | static evaluation mean / std / min / max (and percentiles) of B1, wdl-00, wdl-15 on the same positions | shows whether the ~5 % larger `l1b` range of wdl-15 shifts the centipawn scale, which would distort the fixed margins (RFP, Futility, aspiration window) |
| 2 | Time SPRT 3+0.03 | wdl-15 vs wdl-00, and wdl-15 vs B1 (same engine binary, claim_draw off, Syzygy off) | confirm (or not) the +81.1 Elo of the fixed-node 100k test under real time |
| 3 | Independent seed repeat | retrain wdl-00 and wdl-15 with another seed (e.g. 3) from the same start and compare them | excludes that the jump was a lucky seed-2 outcome |
| 4 | Result-label sample | sample of packB: stored W/D/L byte (byte 26, `result_stm`) vs the real game outcome from the side to move | excludes sign / perspective errors in the label |

Rule: `--wdl-lambda 0.15` is NOT adopted from the fixed-node result. It enters the final Arm-D training only if the 3+0.03 test (check 2) confirms the gain.

Known facts that motivate the checks: wdl-00 / wdl-15 / wdl-25 differ only in `wdl-lambda` (same pack, arch BT-A2, bucket scheme 1, hidden 256, QAT, exporter);
against B1 they additionally differ in start checkpoint (B1 checkpoint instead of N4), lr 1e-4 vs 3e-4 and seed 2 vs 1; the control wdl-00 vs B1 is +2.2 Elo (400 pairs, open).
The WDL tests so far are fixed-node (100k) with 80-160 pairs and early stopping; the pack-level WDL audit has no raw-game mapping.
