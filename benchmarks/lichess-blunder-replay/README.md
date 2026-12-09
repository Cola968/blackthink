# Lichess blunder regression replay (2026-12-09)

Nine diagnostic positions from a 20-completed-game public Blackthink PGN export (9W/2D/9L). These examples are **development regressions, not a blind holdout, training data or Elo test**. Full Stockfish 19 single-thread WASM evaluated each position twice (500,000 nodes per search): unrestricted and restricted to the played move. Both scores are centipawns from the mover's perspective; sensitivity to depth/hash may remain. The reference move is one engine choice, not necessarily the unique good move. EPD `am` records the historical poor move; `bm` is the reference move. Positions are deduplicated by game/ply, not independent samples. Raw exported PGN and credentials are deliberately not published.

## Replay

Requires Python and python-chess. Run with the **actual production candidate binary** and verified loaded network:

```powershell
python benchmarks/lichess-blunder-replay/replay.py --engine <blackthink.exe> --eval-file <N3.bnn> --nodes 200000 --out n3-200k.json
```

Repeat with 1M and 5M nodes, same binary with classical evaluation for diagnostic only, then N4 and each accepted search change. Keep the network SHA and actual UCI load confirmation. The runner records hashes and reference/avoid-move counts; independently adjudicate any other move with a reference search rather than calling it wrong. Smoke test with the local N4 release-finalization executable, **without a production network**, at 20,000 nodes completed 9/9 legal position replays. 2 historical moves repeated, 2 reference moves matched; no production strength conclusion.

## Next steps

1. Reproduce the historical engine source/binary/net/options/logs. Lichess PGN cannot establish identity.
2. Separate evaluation from search: compare root static eval of candidate alternatives; fixed nodes (200k/1M/5M), then fixed depth and controlled ablations of LMR/NMP/RFP/QS, one option at a time. If higher nodes fix choice, investigate ordering/reductions and time allocation. If not, investigate evaluation, training coverage, and correctness. Keep baseline unchanged.
3. Current `codex/n4-campaign` search.cpp calculates a base clock budget with a 30-move default and stops launching another iteration after `soft_ms_/2`; no root PV instability/eval-drop adjustment in that inspected code. Do not infer the live V11 binary uses this source. Experiment with adaptive iteration stopping using own constants, root score change, best move changes, and iteration-cost estimate; preserve hard deadline, latency reserve and ponder behavior. Test in self-play at 2+1 and 5+3, including time forfeits. Fixed-node and movetime behavior must stay unchanged.
4. Check the repeated Sicilian branch (four losses from the same first five moves), especially the two ...gxf6 decisions. Broaden independently generated self-play opening coverage and generate separate own search labels for similar unseen positions; never train on this exact diagnostic set if using it for regression. Evaluate new, independently sampled positions and paired color openings in the strength gate. A book can diversify starts but must not hide a weak evaluator.
5. New NNUE candidates (N4 first; later threat features / pawn relations) and search candidates must pass correctness gates and paired SPRT against frozen baseline. Do not merge a patch on nine positions alone.

References for ideas, not copied implementation: https://github.com/official-stockfish/Stockfish/blob/master/src/search.cpp ; https://official-stockfish.github.io/docs/nnue-pytorch-wiki/docs/nnue.html ; https://official-stockfish.github.io/docs/fishtest-wiki/Home.html .
