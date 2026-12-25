# RESEARCH_ONLY: one bounded rook-race horizon verification

Base unchanged MAX-A2 39f631be163c849088ffe4aa9b77fdf59b7fd0fe, Gen13-c0 SHA256 134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96. No labels/training or external tablebase query. Historical unsealed research loss diagnostic, not independent outcome evidence.

Original FEN 8/k7/6P1/1p6/8/p3R3/6K1/r7 b - - 2 49. Original full PGN history retained in local UCI diagnostic. At 1.5M node request, actual a3a2 forced −1323cp against a1d1 forced −55cp; unrestricted −46cp a1d1. Baseline fresh 5k chooses a1a2 with repetition proxy, not historical a3a2; no reproduction of historical game TT/history/search context is claimed. No local seven-piece tablebase, so no exact WDL claim.

After a3a2 e3a3 a7b6, own NNUE qsearch −31cp, 1-ply −60, 2-ply +74, depth6 +128, unrestricted 80k +1210cp. White quiet g6g7 threatens promotion; Black a2 pawn is obstructed by its own rook a1. This motivates narrow horizon verification rather than a blanket passed-pawn LMR exemption.

Candidate uses compile-only opt-in default off: a single additional normal selective negamax ply at the transition into qsearch, only for R+P vs R+P with up to 8 pieces; an unobstructed sixth-rank passed pawn and opposing seventh-rank pawn obstructed by its own rook. Color symmetric, both sides considered. No in-check node, root, excluded verification, EP/castling, near rule50. Thread-local scope prohibits nested verification extensions along that subtree. Not a scored oracle, not full-width proof; normal search rules remain unchanged.

Actual historical diagnostic at fixed node budgets:
- 5k unrestricted a1a2 unchanged, forced scores −455 and −178 unchanged.
- 80k forced a3a2 −652→−1192, closer to the deeper baseline −1323 (own-engine proxy only); a1d1 −131 unchanged. Root choice unchanged a1d1 (score −125→−161).
- 400k forced a3a2 −1170→−1240, a1d1 −88 unchanged; unrestricted choice a1d1 unchanged.
No actual new root-move gain proven.

Targeted 16 unique fresh synthetic RP/RP positions with paired color swap at 5000 nodes, 32 games, 4W/24D/4L, no caps, neutral. Artificial fixture, no general strength inference. No real-time or NPS measurement on shared host. OFF search object identical to prior A018 source build; ON executable SHA256 1e3d674de8c2d088a7cd21d98cde1b5de57a4126163aca6b00d0aac302411a65. Build/test artifacts privately preserved, no main/champion change. Retain research only; don't scale or promote on these results.

Final verification: 4 existing regression suites (perft, N6 correctness, TT halfmove, search) and dedicated mirror/EP/castling/rule50/material guard test passed. Screen 4,358,253 reported actual nodes, 1,450 plies, penta [0,1,14,1,0]; approximate paired 95% interval ±31.2 Elo, no general strength inference. Exact OFF search object compared with A018 rebuild; baseline linked executable unchanged. Local raw logs/PGNs, scripts, checksums and candidate executable archived. Branch build: `bash research/rook-race-20261225/BUILD.sh` (copy existing Gen13 BNN into run directory; SHA above). No timed claim.
