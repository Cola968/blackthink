# Pawn-break sampler and NNUE-vs-search probe (prepared overnight, nothing run at scale)

## Tools
- `bt-nr/tools/n6_pawnbreak_sampler.py` selects rows from BTDATA1 own-selfplay packs. Output is JSONL (`file, source, row, game_index, stratum`), never a pack; scores and wdl are untouched. Relabelling at a deeper budget stays a separate step (`n6_budget_relabel.py`).
- `bt-nr/tools/analysis/nnue_vs_search_probe.py` (written, not run): RC1 engine + A8F net, Stockfish judge. Resumable JSONL + summary, `--workers`.

## Sampler design
- Break definition = `error_themes.is_break` (legal pawn capture, or a push after which the pawn attacks an enemy pawn) plus "vacates a file within one file of the enemy king". Heuristic, as in the theme analysis.
- Midgame proxy (ply not stored): >= 20 pieces and >= 10 pawns. Castling rights 0, no ep.
- Strata: wing of the break pawn (queenside a-c, centre d-e, kingside f-h) x structure (open: d/e file without pawns; locked: d/e pawn blocked head-on; semi: else) = 9 strata, equal quota (default 50k / 9 = 5,555 each, i.e. ~50k total). A row with breaks on several wings goes to the emptiest eligible stratum.
- At most 3 rows per game_index; dedup by network key (occupancy + nibbles + stm). Chunk order is seeded-random, scan stops when all quotas are full; deterministic per `--seed`.
- `--selftest` (2000 real rows, single core): asserts no excluded key, per-game cap, quotas, no duplicate keys, determinism, seed sensitivity. Result: passed (34 of 2000 selected at quota 4/stratum; 41 forbidden keys, one injected via a FEN-derived key, all excluded).

## Independence and exclusion
- Default source `gen2-run/pack-auto-9/train.btd`: generation-9 own selfplay (`auto-sp-9.log`: 50,000 games, 3,560,477 records, status quarantine-own-selfplay). The A8F diagnostic games are A8F vs external engines (`n6-a8f-games`, scans); they are not selfplay and are not in any pack. A8F error positions come from those external games, so selfplay positions are independent games; only coincidental transpositions could overlap, and those are removed by key exclusion.
- The tool refuses any path containing `pack-auto-8`. I did not read pack-auto-8 or check its game overlap; the argument rests on generation 9 only.
- Excluded keys (and their colour-mirrored variants, since canonical keys in `n6_human_pack` are min(key, mirror)): all 103,790 hex keys of `gen2-run/exclude-keys.hex` (25-byte key = same layout as `network_key`), plus every FEN found by regex in the diagnostic artifacts (default dirs `n6-a8f-analysis`, `n6-a8f-games`, `n6-midgame-themes`: csv, json, jsonl.gz scans, mid-sep, errors-*). Checked: loading gives 341,372 keys incl. mirrors. Holdout suites 504/515 and SPRT openings: I could not locate them as files; they must be passed with `--exclude-fens` (or already be in exclude-keys.hex - lead to confirm).
- Not covered: positions merely near the diagnostics (same structure, one move apart). Exclusion is exact-key only, as in the existing holdout rules.

## Use tomorrow
1. Run the probe first (14 workers; ~400k A8F + ~100k SF nodes per position, ~700-1300 positions, estimate 20-40 min, nps dependent). If NNUE-BLIND is rare, the sampler is low priority (search/time problem, not evaluation).
2. If NNUE-BLIND is substantial: run the sampler on pack-auto-9 (scan is single core python, roughly 1-3 min per 100k scanned rows; expect to scan a few hundred thousand to fill 50k), optionally relabel the selection deeper, and add it as one additional stratum in a later controlled training with the identical protocol (same net, epochs, loss, seeds, validation) versus the control without it. Never a loss weight or eval bonus for breaks; judged only by the standard gates.

## Risks
- The break heuristic is crude (many "breaks" are plain captures); strata may be dominated by trivial captures. Check the selection's stratum/capture mix before training.
- Selecting by position type shifts the data distribution; a gain on breaks may cost elsewhere (needs the regular SPRT).
- Selfplay labels of selected rows come from the same search that is being questioned; without deeper relabel they add emphasis, not new information.
- Midgame proxy by piece/pawn counts includes late-opening and early-endgame rows; game_index cap is only a loose substitute for ply separation.
- Leakage remains if the holdout/SPRT opening sets are not in the exclusion inputs.
- Probe: SF 64k is itself a noisy judge; NNUE-BLIND compares A8F's own deep evals of two lines and can be wrong when both are tactical; paths for engine/net/SF assume the current layout.
