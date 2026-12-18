# N6 independent search laboratory — 2026-12-18

## Decision
Advance **LMRDiv=175** (previous 225) as an isolated experimental candidate, **not** a release or champion promotion. Both arms used Singular=1. The source change is limited to the LMR default and matching UCI declaration; it can be reverted via UCI LMRDiv=225. With 25k nodes the independent disjoint-book confirmation scored 84/190/46 across 320 games, +41.5 Elo [18.0,65.3]. Equal 12 ms/move screen scored 39/92/29 (160 games), +21.7 [-12.2,56.1], thus not conclusive under time control. The mean per-game average wall time was 11.645 ms candidate and 11.643 ms control. No actual current Champion A10W/A8F network was locally available: this result is conditional on the older H512-25M network and the frozen source, not official CCRL Elo, not a promise of +41 Elo on the current champion.

## Method and provenance
- Source: `4d00a0484c7437828e0ed7acf6d2fef9279c4f07` (Claude N6 search candidates); all 40 retrieved source/test/CMake/AGENTS blobs checked against Git object IDs.
- Linux isolated execution environment, AMD EPYC 9V45, 9 logical CPUs; GCC 14.2.0, C++20, `-O3 -march=x86-64-v3 -DNDEBUG -pthread`, single-threaded engine, 64 MiB hash. No Windows host processes or ongoing calibration changed. Test executables compiled without NDEBUG but linked against release core objects; preexisting test_futility_check private macro required pre-including sstream with GCC14.
- Network H512-25M: SHA-256 `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`; handshake explicitly checked hidden=512 on every engine. Original base binary SHA-256 `471999d742cbf655969875aaa6858ae61739f067429639cd2f1c4c45dee3b2f0`.
- Book `tools/openings/balanced_8ply_confirm.txt` SHA-256 `49149042d7f06dabc386b83a3ab148b924fc15b8b438a123b433e2341bb73ca8`; Python random.Random(181226).shuffle on non-comment lines. Each opening played in both colors with fresh engine processes. Draw claims enabled; 320-ply cap scored explicitly as draw (counts below); no eval adjudication, illegal moves/EOF fail the run rather than count as a loss. Fixed-node matches were concurrent, time test was run after all fixed-node jobs and the speed benchmark had stopped, 4 workers. Other users on the shared Linux host cannot be excluded. Fixed nodes are not a time control.
- Singular=1 on both sides, all other options default except selected factor. LMR pilot openings 0–119, confirmation 120–279, time 280–359 of the shuffled book; distinct as indices, not an asserted proof of no overlap with prior campaigns. Other pilots use prefix of the same book, not independent samples between candidates.
- Magnitudes denote Elo difference (400 log10(score/(1-score))); approximate 95% normal intervals computed on **paired** opening scores (no SPRT, no correction for multiple exploratory comparisons). LMR confirmation used disjoint openings and a different node budget. W/D/L from candidate perspective.
- Raw paired scores: `paired-results.csv`. Reproduction harness: `reproduce.py` (explicit paths, requires python-chess, no external labels). Prototype patch receipts are archived as text, not enabled in the engine; combined prototype contains three options each independently off in all other arms. CounterMove was tested before the later two options were added; original binary hash not retained. The final candidate binary SHA-256 `ffd60ef0c00516c3f37250ac0686649dd43bd6eca9ac827d45cf32dc7804be66`. Other binaries are not uploaded.
- The 12 ms test uses UCI go movetime 12, Move Overhead=0 (not 10+0.1, not CCRL). It is a useful time sensitivity probe, not a release gate.

## Results
| Option | Per move | Games | W/D/L | Elo | Paired approx. 95% | Cap draws |
|---|---|---:|---|---:|---|---:|
| CounterMove=1 (priority reply) | 5,000 nodes | 128 | 29/60/39 | -27.2 | [-69.0, +13.9] | 1 |
| SEDepth 8→6 | 25,000 nodes | 240 | 52/123/65 | -18.8 | [-48.4, +10.5] | 0 |
| LmrHistScale=4096 | 5,000 nodes | 240 | 76/89/75 | +1.4 | [-33.4, +36.4] | 0 |
| LmrCut=1 | 5,000 nodes | 240 | 64/100/76 | -17.4 | [-48.5, +13.4] | 0 |
| LMRDiv 225→175, confirmation | 25,000 nodes | 320 | 84/190/46 | +41.5 | [+18.0, +65.3] | 0 |
| LMRDiv 225→175, pilot | 5,000 nodes | 240 | 71/106/63 | +11.6 | [-19.8, +43.2] | 1 |
| LMRDiv 225→175, equal move time | 12 ms/move | 160 | 39/92/29 | +21.7 | [-12.2, +56.1] | 2 |
| HistCaptureMalus=1, confirmation | 25,000 nodes | 400 | 101/203/96 | +4.3 | [-17.3, +26.0] | 0 |
| HistCaptureMalus=1, pilot | 5,000 nodes | 200 | 59/89/52 | +12.2 | [-17.4, +41.9] | 0 |
| PartialRoot=1 | 5,000 nodes | 240 | 61/105/74 | -18.8 | [-51.6, +13.6] | 0 |
| TTFailLowMove=1 | 5,000 nodes | 200 | 58/86/56 | +3.5 | [-26.4, +33.4] | 0 |
| TTDepthProtect=4 | 25,000 nodes | 240 | 63/115/62 | +1.4 | [-21.6, +24.5] | 1 |
All 2848 games completed; no technical forfeits were counted. Only the LMR divisor confirmation clearly separated from zero. Do not select the other arms on pilot noise.

## Implementation and tests
- LMR is the formula base + ln(depth)ln(move-index)/divisor. 175 vs 225 increases reduction of eligible late quiet moves; checks, captures, promotions and existing guards are not changed. The default in this draft matches the advertised UCI default. Reset to 225 via setoption to run the old search.
- Exact branch build passes perft, search, UCI, futility_check and N6 correctness suites (all exit 0). New UCI/default assertions pass.
- Bench depth 10 on H512 with Singular=1: final candidate default and base binary with UCI LMRDiv=175 match each listed position's best move, score and node count (total 1,197,457). With both set to 225 they match as well (1,357,596). This is an 11.8% node reduction on this bench only; tree/score differences across factor values are allowed.
- Other opt-in prototypes: quiet response ordering (negative), fail-low TT move hint (uncertain), capture-cutoff quiet malus (not confirmed), collision-depth TT protection (uncertain, seven collision-policy unit checks pass), earlier singular (negative estimate), rounded history LMR (uncertain), interrupted-root switch (negative). Keep all off.
- Prior deferred-SEE PR #52 also built successfully; with BadCaptOrder=2 the depth-10 bench had identical per-position moves/scores/nodes across 10 alternating repeats per build (675,467 total), but timing ratios did not show a reliable improvement (median paired baseline/candidate ratio 0.954; median individual times 312 vs 305 ms). Do not promote for speed on this evidence.

## Handoff / follow-up
Run on frozen current A8F/A10W (whichever passes overnight calibration), same build and same accepted search settings, only LMRDiv=225/175. Fresh paired openings; 25k nodes then 10+0.1 SPRT with exclusive resource window (or the project's accepted equivalent). Preserve matched Singular=1 for replication; if actual champion uses different options, explicitly test interaction rather than transplanting the number. Only promote if both relevant gates pass; compare stability, 504/515 as diagnostics, not primary Elo gate. This is a draft branch, no main merge, Lichess deployment, release, or local CPU/GPU interference.
