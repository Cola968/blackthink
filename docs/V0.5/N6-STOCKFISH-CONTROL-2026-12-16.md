# Stockfish 19 as engine under test - reference control (owner-approved, 2026-12-16)

Same protocol as the Blackthink quality gate: Threads 1, Hash 128, Move Overhead 0, fresh game per position (ucinewgame), limits 25,000 nodes and 12 ms, same Stockfish judge (100k nodes, 500k when spread >= 120), gross blunder = judge best >= -150 cp and loss >= 150 cp. Blackthink arms (RC1 exe) in the same invocation on the same positions, rotated order. Exclusive CPU. Tool: tools/n6_sf_control.py; raw: artifacts/n6-gen2/sf-504.json, sf-515.json.

| Suite | Budget | Stockfish 19 | RC1 + H512-25M | RC1 + C_R2 (H256) | both gross (SF, H512) | SF ok / H512 gross | teacher-400k confirms H512 blunder (of those) |
|---|---|---|---|---|---|---|---|
| 504 dev | 25k | 2 | 25 | 19 | 0 | 25 | 4 |
| 504 dev | 12 ms | 4 | 25 | 20 | 1 | 24 | 5 |
| 515 | 25k | 4 | 17 | 18 | 2 | 15 | 4 |
| 515 | 12 ms | 8 | 18 | 17 | 3 | 15 | 4 |

Reading (measured only):
- Stockfish 19 makes 2-8 gross blunders per suite at this budget; Blackthink 17-25. The long-term target of <= 8/504 is not an unrealistic number for a strong engine, and the gap to it is real.
- The number is biased in Stockfish's favour: the judge is the same Stockfish, scoring Stockfish's own move with the same evaluation, so the Stockfish count is a lower bound. As a second opinion the own teacher (N5.1 + C_R2, 400k nodes) re-scored the positions where Stockfish is fine and H512 is gross: it confirms the blunder in only 4-5 (504) and 4 (515) of 15-25. The teacher is biased in the opposite direction (it shares Blackthink's evaluation), so neither judge settles the true size of the gap.
- Stockfish also gets some positions wrong that H512 solves (2-3 on 504; 515: see JSON), i.e. the sets are not nested.
- The 515 holdout is easier for Blackthink than the 504 suite (17-18 vs 25), consistent with the 504 suite being built from earlier failures.
- Categories of 504 positions Stockfish solves and H512 does not (25k): convert 7, quiet defence 7, draw defence 5, king 4, strategy 1.
No strength claim; no Elo conclusion from this table.
