# N6 independent root-cause research (2026-12-14)

Status: independent diagnosis; not a release, not a production patch. Existing H512-25M and Claude/Codex work remain untouched. Tests ran in a separate Linux environment, not on the owner's Windows CPU.

## Exact endgame counterexample, real match short-097 ply 112

Initial FEN: `8/2p5/1p6/4n2P/p7/3N2P1/1k2K3/8 b - - 1 56`.
Both baseline and correctness RC choose Nxd3 (e5d3). RC gives 0 cp at depth 19 with 500k nodes, PV Nxd3 Kxd3 a3 h6 a2 h7 a1q h8q Kb1 Qh1 Ka2 Qa8 Kb1 Qh1. SF11 judges the move substantially worse than Kc3 (b2c3): loss 751 cp in the 500k comparison. SF11 scores are estimates.

After Nxd3 Kxd3, the exact 7-piece board is `8/2p5/1p6/7P/p7/3K2P1/1k6/8 b - - 0 57`. The Lichess tablebase independently returns category loss for Black, DTZ -1, every legal move leads to a win for White. See [raw response](independent-audit/N6-SHORT097-SYZYGY-ORACLE.json). This proves the draw evaluation of the continuation is wrong, NOT the game-theoretic result of the original nine-piece position or the correctness of every SF11 reference move.

Existing repository branch chatgpt/syzygy-wdl-oracle implements a root-only opt-in max-5-piece probe. It does not solve this nine-to-seven transition. Active tested RC has no Syzygy option.

## Distinct finite-budget failure, real match short-077 ply 73

At forced 500k per root move, RC evaluates b5 (b4b5) +567 cp and Bd4 (e3d4) +318 cp; SF11 evaluates +643 and +46 respectively. Unrestricted RC selects Bd4. The good move wins the branch-local forced comparison, but the bad branch is also substantially overvalued. Separate forced searches give each move a different allocation and window; this is evidence of search budget/ordering and evaluation interaction, not proof of a specific cutoff bug. Root ordering, completed depths, aspiration and re-search, reductions and TT bound provenance need tracing. A second example short-013 ply58: h5 +62 versus e5 +45 (SF11 +85 versus -130).

Twelve targeted practical positions from earlier match audit: baseline 7/12 and RC 8/12 gross at 100k; baseline 8/12 and RC 6/12 at 500k. This is a deliberately difficult selected subset, not a population-wide blunder rate. In short-023 ply35 the RC's legal pinned-attacker SEE accounting is correct; do not revert a sound legality fix simply because the changed search tree picks a worse move. Diagnose the tree rather than optimizing these exact FENs.

## Research and proposed bounded implementation

1. Reuse Fathom plumbing from the existing Syzygy branches only after reviewing compatibility with current RC; do not overwrite newer search fixes. Implement opt-in in-tree WDL probing for covered positions (non-root), with configurable piece/depth limits and disabled-by-default exact baseline parity. Fathom's public tb_probe_wdl rejects nonzero castling or rule50; only use supported conditions. Correct terminal mate/stalemate and path-dependent repetition/Rule50 logic must take precedence. Treat missing dependencies, unavailable files and TB_RESULT_FAILED as ordinary search fallback. Correctly handle cursed wins and blessed losses; preserve distinction between mate scores and tablebase WDL bounds, coherent PV, TT path/rule50 semantics and concurrency. Keep root DTZ choice distinct. Do not query public online tablebase endpoints during live play.

2. Create deterministic regression for nine-piece starting board and seven-piece child; independently verify table covers the material class and all necessary capture/promotion dependencies. Do not claim original root best move exact unless proven. Test disabled parity, missing/corrupt or unsupported table files, repetition, mate/stalemate, EP/promotion, both colors, multithread probes, rule50 edge cases, time management and wall-clock costs. Evaluate existing 504 dev, frozen holdout and full game matches only after correctness. Preserve old RC sound fixes. Full seven-piece tables are far too large (roughly 16.7 TiB additional); three-to-five pieces are ~939 MiB, six additional ~149.2 GiB. Download only explicitly approved local material with sufficient space, on D: rather than filling C:. Seven-piece targeted material is useful only with verified dependency coverage. Start without TB in bullet until I/O/timing is tested.

3. Search efficiency: paired root move node and depth traces (quiet candidate vs premature alternative) with actual history, same binary and net; single toggles for qSEE/main SEE, NMP, RFP, full fractional/integer LMR, TT cutoffs in both main and qsearch, futility. Include baseline control and nearby budgets. A move change alone does not establish a causal algorithm error. Validate guard changes against broad independent suites and matched-time SPRT. Improve capture/continuation history only following evidence. Avoid sweeping pruning disablement, fixed minimum nodes in time trouble, or fitted position-specific heuristics.

4. Practical test: 500-game independent external fixed-budget comparison preplanned on 25 opening lines, five opponents, paired colors and arms. Last verified 253/500 at 22:24:28 UTC. External opponents use their documented fixed nodes/depth baselines, not CCRL time controls; do not infer an absolute Elo from this setup. Workspace connection dropped before final data and ongoing ablation/trace runs could be checked. No new result or completed fix claimed.

## Primary references

- Lichess exact oracle: https://tablebase.lichess.ovh/standard?fen=8/2p5/1p6/7P/p7/3K2P1/1k6/8_b_-_-_0_57
- Lichess tablebase information: https://lichess.org/tablebase
- Fathom public interface: https://github.com/jdart1/Fathom/blob/master/src/tbprobe.h
- Fathom integration: https://github.com/jdart1/Fathom
- Stockfish search including in-tree TB use, LMR, aspiration and time allocation: https://github.com/official-stockfish/Stockfish/blob/master/src/search.cpp
- Graph-history interaction: https://cdn.aaai.org/AAAI/2004/AAAI04-102.pdf
- Search references: https://www.chessprogramming.org/Quiescence_Search ; https://www.chessprogramming.org/Static_Exchange_Evaluation ; https://www.chessprogramming.org/Late_Move_Reductions
- Stockfish testing guide: https://official-stockfish.github.io/docs/fishtest-wiki/Creating-my-first-test.html
- Stockfish win/draw/loss calibration: https://github.com/official-stockfish/WDL_model

## Handoff

Claude: investigate safe opt-in local in-tree WDL probing and exact regression; only build/test on CPU handoff. Codex: finish evidence-driven root trace and broad speed/quality testing; reject regressions without rolling back sound correctness fixes on a single case. Keep H512 and existing release gates immutable, report separate quality and game-strength outcomes, and coordinate CPU ownership. Independent research did not change production code or activate Lichess.
