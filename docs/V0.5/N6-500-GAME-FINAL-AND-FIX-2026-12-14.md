# N6 external follow-up: all 500 real games completed

Independent Linux fixed-budget comparison, exact H512 unchanged. 25 opening lines × 5 opponents × 2 colors × 2 variants, all 500 valid; no own technical failures. BT fixed 20k nodes. Stash and SF11 fixed 20k nodes; Weiss 1.0 depth 8, Weiss 1.3 depth 6, Laser 1.3 depth 7. These are deliberately fixed conditions, NOT equal real-world wall time or CCRL Elo. 

| Opponent | Base points / 50 | Correctness RC + check filter points / 50 |
|---|---:|---:|
| Laser 1.3 | 34 | 35.5 |
| Stash 27.0 | 44 | 42 |
| Stockfish 11 | 15.5 | 17 |
| Weiss 1.0 | 42 | 42.5 |
| Weiss 1.3 | 38 | 39.5 |
| TOTAL | 173.5 / 250 (69.4%) | 176.5 / 250 (70.6%) |

Base W/D/L 153/41/56, RC+filter 154/45/51. Paired 125 opening/opponent blocks: +1.2 percentage points, cluster bootstrap interval [-4.4,+6.8] pp. Earlier interim negative outcome did not persist. No clear superiority or non-inferiority proof, no absolute Elo estimate. This experiment bundled the correctness changes and separately parity-tested geometry prefilter; it cannot identify individual patch strengths. 

Game terminations: 414 checkmate, 66 threefold repetition, 11 insufficient material, 6 fifty moves, 3 stalemate. Original 500-game records are preserved in [CSV](independent-audit/N6-500-GAMES-FINAL.csv), PGN [1](independent-audit/N6-500-GAMES-PART-1.pgn), [2](independent-audit/N6-500-GAMES-PART-2.pgn), [3](independent-audit/N6-500-GAMES-PART-3.pgn), [4](independent-audit/N6-500-GAMES-PART-4.pgn), [5](independent-audit/N6-500-GAMES-PART-5.pgn). Screening all 29,696 Blackthink moves is running separately, followed by higher-budget confirmation. Do not equate wins/losses with blunder counts or report final blunder rate before completion.

## First root challenger experiment

One additional one-ply null-window trial for at most two cheap, narrowly failing, reduced root quiet moves per aspiration pass. Exact original RC vs modified RC, 25k nodes, 504 positions, 64MB hash, one thread. 8/504 different moves. Six changes improve the SF11 500k forced-move score and two worsen it. One improvement in the four selected persistent real-game positions at 500k (short-077 ply 29 d5b3); other three not rescued, including short-077 ply 73. At development index 20, SF11 reference 0 cp; baseline -68, candidate -496: new large loss. Reject as standalone release fix. A single rescued position is not enough. 504 cached judge counts for both variants 24 known gross, 468 known non-gross, 12 unknown each; no fake credit for unknown. Independently rejudged all 18 changed/unknown comparisons; mixed judge versions must not be presented as an official 504 gate.

## Endgame mechanism implemented separately

See branch [chatgpt/n6-syzygy-in-tree-20261214](https://github.com/Cola968/blackthink/tree/chatgpt/n6-syzygy-in-tree-20261214), acceptance report 900 independent WDL comparisons, 120 successful integrated searches, 504/504 disabled parity. New feature is opt-in and not combined with the failed challenger change. The seven-piece material files needed for the original counterexample are not locally installed.

No changes to main, existing Windows CPU jobs, networks, Lichess or production package.
