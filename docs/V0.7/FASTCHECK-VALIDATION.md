# FastCheck (ChatGPT patch 07-fast-gives-check) - independent validation on Windows (Ryzen 7 5700X), 2026-12-20

Source: patch text delivered by the owner (not a file on this machine; Blackthink-FastCheck.patch / the two ZIPs were NOT found on the PC, only the pasted patch + README excerpt). Applies to 81a32c7 with whitespace-insensitive matching (`patch -l`). Built as variant B beside the unchanged baseline A, identical flags (clang 23, -O3 -DNDEBUG -static, 64 MiB stack).

MEASURED (this machine):
- Correctness: exhaustive tree check `check_gc.cpp` (8 start positions incl. kiwipete, EP/castling/promotion tests): **17,734,844 legal moves, 440,899 checking moves, 3,532 en passant, 156,344 castlings, 140,728 promotions: 0 mismatches** of `gives_check(m)` vs make/in_check/unmake; FEN unchanged.
- Search parity A vs B (Gen13 c0, 20 equality FENs, fixed nodes): **100,000 and 1,000,000 nodes/move: 0 differences** in bestmove, depth, score, node count and PV.
- Regression: perft and search ctest pass for A and B. (The `search` test needs a 64 MiB stack: with the default 1 MiB Windows stack it crashes with 0xC00000FD on the UNCHANGED baseline - a test-harness issue, not an engine defect.)
NOT YET MEASURED: NPS (needs an exclusive window), time-control strength, PGO (C) and combined (D), N7-A net, different game phases. ChatGPT's Linux numbers (+9.4 % / +17.2 % NPS, +43.7 Elo pilot) are NOT reproduced yet and must not be quoted.

Plan: variants A (baseline) / B (FastCheck) / C (PGO) / D (both): NPS in exclusive window with alternating runs (Gen13 c0 and N7-A, early/mid/late positions, >=5 repetitions, worst case reported), PGO training positions (synthetic roots) separate from benchmark/confirmation positions; time-control test 10+0.1 exclusive, same net.

## Stand 2026-12-20 19:45
- Gebaut (Windows, clang, identische Flags): A Baseline, B FastCheck, C PGO, D FastCheck+PGO (0.6.0-Quelle); MA/MB (Mirror-Quelle, N7-A); MC/MD (PGO) in Arbeit.
- PGO-Training: 160 synthetische Wurzeln (Seed 777, 100k Knoten, Gen13 c0), getrennt von den Benchmarkstellungen (Seed 4242, Audit-Set).
- Suchparität bei 1.000.000 Knoten/20 Stellungen: A=B=C=D (0 Abweichungen).
- NPS-Benchmark (tools/n7_nps_bench.py) wartet auf exklusives cpu_tc-Fenster ab 2026-12-21 09:20. Keine NPS-/Stärkezahlen gemessen.
