# N4 fast export pilot (2026-12-09)

Independent experimental branch; no production adoption yet. The optimized exporter skips claimable-threefold replay only until the first duplicate exact python-chess 1.11.2 transposition key, then falls back to original claim_draw=True. It retains automatic draws, fifty-move claims, legal move and sample/result verification. Other python-chess versions always use the original outcome path. Game SHA is computed from the exact bytes parsed. Disposable SQLite indexes use memory journaling, 64 MiB cache, synchronous OFF, and bounded export transactions (4096 games). Shards still flush/fsync and publish through atomic rename. Interrupted exports are discarded, not resumed from a partial SQLite index. No source game edits.

## Observations

Local isolated Linux test, one export worker, 128 distinct deterministic Blackthink N3 self-play games (4000/400 nodes, 8 random plies, sampling every 3, max 300). 2800 accepted positions. Baseline 4.133174 s, candidate 1.367104 s (3.0233x). Both datasets passed verify_dataset. All shard bytes, all filter counts, split, phase, game hashes and other manifest fields identical except intentionally changed exporter_sha256. 23,302 outcome comparisons on legal random walks, explicit repetition and fifty-move edges matched. Existing 5 tests (including real engine repeat/resume) and 4 new tests passed; the latter also verify 1-vs-2-worker parity. Single small experiment, not a Ryzen/Windows or full-production speed estimate. No new training labels, no Elo claim. D1–D6 and real pack checks still required.

## Handoff

Do not restart the currently active snapshot export or production generator based on this pilot. Use only a separate checkout and an immutable completed-game snapshot for a paired Windows export benchmark; ensure equivalent shard hashes and manifest apart from exporter hash, verify_dataset, pack verification and D1–D6. The generator's config/implementation hash must remain unchanged; do not use this changed nnue_data.py to resume existing generation. After proving speed under isolated conditions, use the exporter for future exports at a safe stage boundary with a new hash-bound manifest. Keep existing raw games, splits, N3 teacher, and current supervisor intact. Treat temporary SQLite files as disposable. Never run two writers targeting the same output. Do not start a parallel GPU trainer. Main unchanged.

## V2: fused export and pack pipeline

During verified replay, compute the canonical FEN once and filter the sample directly from the validated board and legal move. Events remain local until the whole game, including terminal result, passes validation. The separate dataset verifier hashes the same canonical FEN fields once. The BTDATA packer writes occupied-square nibbles directly and the pack verifier checks the same piece codes and WDL without building unused chess.Piece dictionaries.

Median of three alternating isolated runs on the same 128-game/2800-position corpus (seconds):

| Stage | Original | Fast V1 | Fast V2 |
|---|---:|---:|---:|
| Export | 3.865418 | 1.350748 | 0.914042 |
| Verify JSON dataset | 0.437867 | 0.436935 | 0.300066 |
| Pack including source audit | 0.696541 | — | 0.516591 |
| Verify BTDATA | 0.031402 | — | 0.005996 |

All export shard SHA-256 values and manifests matched except exporter identity. Pack manifests and every binary shard SHA-256 matched apart from packer identity (common source). An additional 4959 legal positions were packed against the original implementation byte-for-byte; all 11 regression/integration tests passed, including corruption with recomputed file checksum. D1–D6 unchanged and still mandatory. No production or Windows throughput claim. Do not mix generator implementation hashes in an existing run. Future production export requires separately verified, hash-bound exporter/packer identities and all existing gates.

## V3: verified legal-move terminal fast path

For standard chess with the pinned python-chess version, the validated non-null legal move rules out checkmate and stalemate. When no repetition key has duplicated and the halfmove clock is below 99, the only applicable remaining terminal rule is insufficient material. All uncertain cases use the original outcome path; after an irreversible move the slow repetition state may be reset, consistent with python-chess claim history. The final game outcome still uses the full outcome path as appropriate. Null moves retain the old outcome logic. Unknown python-chess versions fall back to the original outcome.

Three alternating runs on the same 128 real N3 games / 2800 accepted positions:
- Original export median 3.846212 s; V2 0.885189 s; V3 0.663368 s (5.80x vs original; 1.33x vs V2).
- Dataset verification original 0.423067 s; V3 0.284393 s.
- Identical SHA-256 for all export shards and all manifest fields except exporter identity.
- Existing five exporter tests and five regression tests passed, including explicit insufficient material, 50-move, history reset and randomized legal-move outcome parity. V2 packer unchanged, two pack checks passed on V2 source.
- No D1–D6 bypass; no change to main, generator production data, or live Lichess. Windows isolated benchmarks and quality gates still required before adoption.
