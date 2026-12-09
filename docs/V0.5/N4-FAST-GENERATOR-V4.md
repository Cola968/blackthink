# N4 fast generator V4

Derived from V3; preserves native teacher search policy, nodes, sample selection, record format and move ordering. No foreign data/code. No production changes.

- Ordered leaper destinations and bitboard ray enumeration replace mailbox traversal.
- Tactical slider generation skips rays with no enemy piece and selects only the nearest blocker.
- Virtual occupancy tests legal aftermath for king moves, pins, check evasions, en passant and castling without a full make/unmake; capture masks exclude the captured opponent piece.

## Evidence (Linux Xeon Platinum 8573C, GCC 14.2)
Three interleaved eight-game single-CPU repetitions, N3, 4000/400 nodes, 16 MiB hash:
- V4 LTO vs V3 LTO: 0.487798 s -> 0.422217 s (1.1553x).
- V4 LTO+PGO vs V3 LTO+PGO: 0.459403 s -> 0.371961 s (1.2351x).
- Original frozen pre-SEE native vs V4 LTO+PGO: 2.736292 s -> 0.374715 s (7.3023x). Both produced 918 plies and 288 raw samples, every non-timing field identical.
- Extended 64-opening parity: 7,984 plies and 2,513 raw samples, all non-timing fields identical to V3.
- Random legal/tactical differential with V3: 125,184 positions, 3,669,315 legal moves, 466,582 tactical moves, ordered digest 462090131095bdf1. Includes special positions and perft; board and hash restoration checked.
- The worker scaling tool smoke passed for 1,4,8 workers; all outputs preserved identical digests on 256 jobs per run. Cloud medians 1100,3344,4571 games/min. These short repeated opening fixtures are not real unique filtered training positions and are not for training.

## Reproduction / local adoption
Same toolchain and flags for comparisons; PGO training input uses the 64-opening fixture, throughput input separate eight openings. See V3 notes. Run CTest and native parity on actual Windows release binaries before deployment. Ensure a safe isolated benchmark window; never overlap production or live match load when measuring:
```
python tools/benchmark_worker_scaling.py --native PATH_TO_NATIVE_EXE --net PATH_TO_N3 --openings docs/V0.5/N4-HOTPATH-OPENINGS64.txt --workers 8 12 16 --repeat 32 --runs 3 --out worker-scaling.json
```
Choose measured best worker count, not the greatest count. Also benchmark actual production accepted distinct position rate including file/export/validation costs separately. Do not mix existing frozen campaign shards under new hashes. Do not relax D1-D6 or final strength gates. A 25M generation in under 2h requires 12.5M usable positions/hour, i.e. about 10x the original 20h projection. V4 is a candidate, not an actual Ryzen result. No Elo gain claimed.
