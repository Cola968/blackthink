# N5 and SMP independent experiments
Do not combine architecture, hidden width, data and search changes in one match.

| Stage | Change | Frozen controls | Gate |
|---|---|---|---|
| 1 | Existing BT-A3 pawn-pair H256, e50179c | same N4 own-data split, batch schedule, H256 A2 comparator | incremental/full accumulator + C++/Python export parity; symmetry, promotions, EP, king bucket transitions; memory, wall-time; fixed nodes + STC |
| 2 | H512 only | winning Stage1 feature map; same data and training budget with explicit width-specific warm-start policy | AVX2/scalar exact parity, lazy accumulator A1/A2/A3 tests, VRAM pilot, NPS; equal time and equal node tests |
| 3 | Independent attack/defence threat features | same winning width/data, own feature specification | full/incremental parity after sliders, pins, discovered attacks, king move and EP; saturating accumulator safety and measured update density; time-control wins |

Use own labels and held-out game IDs frozen across all arms. Train duplicate
seeds where resources allow. Export checks before matches, then 3+0.03
screening, 8+0.08 STC and 30+0.3 LTC; record WDL, penta, LLR, hashes and CI.
No absolute-Elo inference from internal SPRT.

## Lazy SMP separate from N5
Existing claude/lazy-smp is an experimental independent branch. Port to the
accepted N4-Fast source only after its single-thread bench traces match. The
64-byte TT cluster change was single-threaded; establish safe concurrent
publication/probe and C++ data-race freedom before mixing them. Thread-safe
stop, ucinewgame, hash clear/resize, node/time accounting and root selection
required. Do not let helper threads overwrite a stronger completed PV.
Use TSAN where available and stress stop/ponderhit at random depths.

On Ryzen 5700X map logical CPUs to physical cores with OS topology; pin
1,2,4,8 to distinct physical cores and 16 to all SMT threads. Bench each
configuration five times, alternating order and reporting median/range.
Record total nodes and nodes per second, depth distribution, PV legality,
time-to-depth, power/thermal behavior, zero forfeits. Compare equal time
per move separately from fixed total nodes. Run matches sequentially or
allocate disjoint cores to both sides; do not compare a starved baseline.
Depth+1 on odd helpers is a separate default-off diversification hypothesis,
not automatically enabled. Same net, TT size, book, time controls;
claim_draw=False, Syzygy disabled. Prefer 8 over 16 only if measured strength
and deadline safety justify it. No hardware-dependent Elo prediction.
