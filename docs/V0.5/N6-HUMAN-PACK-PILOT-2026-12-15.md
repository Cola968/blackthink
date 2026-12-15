# N6: bounded independent human-game pilot pack
2026-12-15, isolated follow-up to a7568c27330a9082c9d45b9eaa0e0c51600876a7.
No data downloaded, no label generation or training started, no engine/search changes. No exception to the human-only policy inferred.

## Input and provenance
Use a legally reviewed local PGN of completed independent human standard games. The official rated game exports at https://database.lichess.org/ are published under CC0 (do not confuse broadcasts, which have different terms, or the Stockfish-evaluation export). The separate filtered elite database at https://database.nikonoel.fr/ may save parsing time, but review its exact source, terms and human-game independence first. Neither high Elo nor PGN headers alone proves human play or absence of cheating. Exclude bot games and all known Blackthink games. Do not copy external engine evaluation comments or train on test positions.

Review the original PGN and create a source receipt with real fields:
```json
{
  "pgn_sha256": "<actual SHA-256>",
  "independent_human_games": true,
  "source_game_independence_verified": true,
  "source": "<exact reviewed dataset and origin>",
  "license": "<verified rights>",
  "reviewer": "<actual reviewer>"
}
```
Only attest these facts when supported by evidence. Do not fabricate a review.

Provide CSVs with a fen column for every used dev/historical suite and a newly sealed independent prospective suite. Provide nonempty text file of known source-game trajectory hashes for exclusion (one lowercase 64-hex digest per line): SHA256 of standard initial FEN + newline + full sequence of UCI moves separated by spaces, no trailing newline. If historical cases lack original trajectory metadata, document that limitation; the new prospective game sources must be independently disjoint and the old case keys still excluded. No reuse of an exposed 515 as a pristine holdout.

## Select (read-only original inputs)
Requires host python-chess. Verify host tests first:
```powershell
python -m unittest discover -s tests -p "test_n6_human_pack.py" -v
python tools/n6_human_pack.py select --pgn "$PGN" --source-review "$SOURCE_REVIEW" --exclude-csv "$DEV504" "$HIST515" "$SEALED_HOLDOUT" --exclude-game-hashes "$BLOCKED_GAMES" --out "$SELECTION" --max-positions 100000 --min-elo 2200
```
Default limit 100k selected positions; up to 250k for bounded follow-up. Every fourth ply after ply 12, phase determined by game hash. No check positions. Game-level split, deterministic 10% validation. Deduplicate full trajectories and feature keys canonically with color/rank mirror; exclude feature keys of all supplied suites. Preserve complete selected game histories and result perspective in immutable selection. Selection is not a globally random sample; Elo is the source rating, not calibrated cross-pool strength.

## Label with own teacher (only explicitly approved exclusive CPU)
```powershell
python tools/n6_human_pack.py label --engine "$MATCHED_N51_EXE" --net "$C_R2_BNN" --selection "$SELECTION" --source-pgn "$PGN" --source-review "$SOURCE_REVIEW" --exclude-csv "$DEV504" "$HIST515" "$SEALED_HOLDOUT" --exclude-game-hashes "$BLOCKED_GAMES" --out "$HUMAN_PACK" --workers 6 --execute --exclusive-cpu-confirmed
```
Exact matched N5.1 UCI teacher receipt hash 5f101e9260f516e0de9bde658f3d76045801d3ead2be402bc7102dd670277410 and C_R2 hash 43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5 required. Fixed 40k nodes, 1 thread per worker, 16 MiB hash per worker, exact receipt's seven search flags, fresh UCI game and retained legal move history at each position. This is intentionally a different fixed-node-budget label recipe to the old soft-spike campaign. No external weights/labels/engines. Omit score bounds, mate, >1000cp, captures and promotions as teacher best move; never use the human move as a substitute for teacher best move. Holdout and original source digest verified again before labeling. Every retained row BTDATA1, signed cp side-to-move; human game result kept separately. One training shard and one validation shard suitable for bounded runner. Create independent output directory, no mutation of original pack/engine; no automatic continuation if interrupted. 64 deterministic accepted rows per split freshly searched at 100k nodes; report actual cp differences, sign and move changes and missing/deep-filtered rows (not reference truth). All original label IDs, raw scores/depth/nodes and accepted/rejected dispositions recorded.

Read qc.json and human-review-template.json. The latter is deliberately NOT approved and every review gate false. Review actual PGN identity and source game exclusions, split/key checks, label quality and original QC report for suitability. Only then record affirmative manual receipt in a new file, passing qc.json hash/content to tools/n6_wdl_pilot.py as documented in N6-WDL-FIX-PILOT-2026-12-15.md. For the small human pack, predeclare `--batch 2048` in the A/B runner (same in both arms) to avoid a pilot with only a handful of optimizer updates. Check reported completed steps, do not interpret a very tiny pilot as a conclusive strength experiment. No GPU job before separate owner approval and exclusive resource handoff. Sealed prospective acceptance and paired strength still required.

## Tests and limitations
Five tests collected here: four passed (exact/mirror identity, exclusion bytes + game membership, source hash, synthetic pack and cross-split duplicate rejection); real PGN replay integration skipped because python-chess absent. Host PGN test mandatory. Combined human importer + existing guarded WDL suite: 16 collected, 13 passed, 3 skipped (PGN and both Torch host tests). Python syntax checked. Actual own UCI teacher and real PGN files not available in this executor, so no claimed labeling throughput, QC pass, human dataset results, training or improved strength. The source receipt is an operator attestation, not automatic human identity detection. A small pilot may determine direction but not meet the final <=8 objective.
