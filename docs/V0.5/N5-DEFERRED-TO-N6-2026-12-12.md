# N5 search SPRT queue: controlled stop, remaining candidates DEFERRED to N6 (owner decision 2026-12-12)

The search-option SPRT chain was stopped in a controlled way at 10:3x on 2026-12-12 (chain process tree only: n5_search_sprt.py, its sprt.py, fastchess and the bt-v5s engines; the Lichess bot and foreign
processes were not touched). Status marker in `gate6/chain.log`: `CONTROLLED STOP (EARLY_CUTOFF_DEFERRED_TO_N6)`. The line "end search option SPRTs" was NOT written — the chain did not end by itself.
The last regular decision was Razor (H1 at 10:23:55). ProbCut had played 20 pairs (LLR -0.11, far from any bound) and was stopped; its partial state is archived and counts as INCOMPLETE.

| Candidate | Status | Note |
|---|---|---|
| ProbCut | DEFERRED (INCOMPLETE, 20 pairs) | partial state `opt-ProbCut-stc.jsonl` kept; a restart would resume it |
| QDelta, NodeTM, LMP | DEFERRED (not started) | |
| CorrHist | DEFERRED (not started) | earlier N4 result -34.9 Elo; stays last |
| Singular | DEFERRED (not started) | B03 (RFP/razor in exclusion nodes) fixed, option default off |

No result of these candidates exists; no claim about them is made. Finished tests (24 incl. fixed-node and Q43) with options, binary hashes and verdicts: `results/n5-2026-12-12/candidates.json`;
logs, JSON states and done markers per gate plus zipped PGNs next to it; calibration report in `results/n5-2026-12-12/calibration/`.

## H1 search results of the isolated tests (3+0.03, one option on, same binary, B1 net) — basis of the combined N5 test
Futility +37.1 [+12, +63] (H1 +15 bound); Lazy SMP 2 vs 1 thread +65.9 and 4 vs 2 threads +79.5 (more cores at equal time, evaluated separately);
HistGravity +42.6 [+25, +61]; SEEPrune +55.1 [+34, +76] (last progress line at 280 pairs; the ordered-replay decision H1 fell at pair 284, LLR +2.96); Razor +52.5 [+31, +74] (H1 at pair 251, LLR +2.96).
HistGravity+ContHist (+44.2) and HistGravity+LmrHist (+40.0) are also H1 but not better than HistGravity alone. Rejected / not adopted: QSeeChecks -18.3, q43 -48.1, LmrAdapt -11.9, CaptHist -0.3.
Open at the 600-pair maximum: BadCaptOrder 1/2, LmrCut, q43b (+6.9), IIR (+19.4).
Isolated gains are not additive; the combined test decides.
