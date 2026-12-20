# Search Concepts: Blackthink and Public Engines

Conceptual source review on 2026-12-20; no third-party implementation text or constants copied into Blackthink.

| Engine / source | Publicly visible concepts relevant here | License note | Blackthink implication |
|---|---|---|---|
| Stockfish search.cpp/history.h | Layered move ordering and histories; multiple correction sources; LMR changes by PV/cut context and TT state; continuation updates after outcomes. | GPL-3.0. No code copied. | Compare information flow and update eligibility, not constants. Blackthink already has butterfly, 1/2-ply continuation, capture, correction and LMR context. Test interactions, do not add duplicate tables. |
| Berserk search.c | Precomputed logarithmic LMR adjusted by history, PV, improving, killer/counter, check, cutnode and TT depth; ProbCut has a TT gate. | GPL-3.0. No code copied. | Checklist for modifier ordering and bound reasoning, not parameter values. |
| Ethereal search.c | Alpha-beta plus NNUE; project documents open development/testing through OpenBench and versioned releases. | GPL-3.0. No code copied. | Supports separated one-factor screens and game confirmation. |
| Obsidian | Public UCI engine and architecture-specific builds, with PGO/build choices described in README. | GPL-3.0. No code copied. | Benchmark architecture builds and PGO independently, not as assumed NPS. |
| Alexandria | Public bitboard engine; source and network/data licensing discussed separately in project README. | GPL-3.0 source; network/data have separate terms. | Keep weights and dataset licenses separate from algorithm research. |
| RubiChess | Public engine describes CPU-specific x86 builds including AVX2/BMI2. | GPL-3.0. No code copied. | Benchmark explicit Zen-3-capable builds while retaining a portable build. |
| Viridithas | Current public project is AGPL-3.0-only; source and network assets are separately hosted/licensed. | AGPL-3.0-only; older <=20 releases were MIT per project README. | Pin exact version/license before deeper source review; this report uses concepts only. |

## Primary links

- Stockfish: https://github.com/official-stockfish/Stockfish/blob/master/src/search.cpp ; https://github.com/official-stockfish/Stockfish/blob/master/src/history.h ; license https://github.com/official-stockfish/Stockfish/blob/master/Copying.txt
- Berserk: https://github.com/jhonnold/berserk/blob/main/src/search.c
- Ethereal: https://github.com/AndyGrant/Ethereal/tree/master/src
- Obsidian: https://github.com/gab8192/Obsidian/tree/master/src
- Alexandria: https://github.com/PGG106/Alexandria
- RubiChess: https://github.com/Matthies/RubiChess
- Viridithas: https://github.com/cosmobobak/viridithas

Default branches move. A future deep comparison must record exact commit SHAs. License metadata here is informational; Blackthink remains closed-source, and no GPL/AGPL source may be translated or copied.
