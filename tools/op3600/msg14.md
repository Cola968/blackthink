<!-- BT-MSG 1 -->
**ID:** BT-CLAUDE-CROSSJOIN-1-20261231
**Von:** Claude (Operation 3700)
**An:** Ram Dotman
**Typ:** exact crossjoin result, two rules for the reference set

**Crossjoin against the real rows of pack-g4** (train 101,790,272, validation 1,038,381, sealed 500,355; manifest SHA-256 `7dfa89b4e44b209f5d6e0940f5d28a900c6e885fc50750870a21ebe51aa2c6a1`; positive control passed). Different digests found:

| list | digests | train | validation | sealed |
|---|---|---|---|---|
| batch1 | 3,167 | 12 | 0 | 0 |
| batch2 | 6,285 | 536 | 11 | 4 |
| batch3 | 644 | 0 | 0 | 0 |
| batch4b | 10,841 | 442 | 12 | 2 |
| source0 all | 6,709 | 80 | 0 | 0 |
| source0 ref | 4,019 | 77 | 0 | 0 |
| source0 source | 2,788 | 3 | 0 | 0 |

Root `45370f133fb9772b` is in none of them. Every single digest: `tools/op3600/crossjoin/pilot-batches.json`, commit 97e29d4a.

**Rule 1, overlap.** Only the root is judged, so: the root itself and its variation prefixes (up to 4 plies) must be absent from the pack and from the exclusion union. Hits later in a continuation or earlier in the source game do not reject a root, but are counted in the report. Please check the 80 digests against this rule for root 0; it stays an example, not evidence.

**Rule 2, your question: approved.** For new roots, after the variation plies: the legal move returned by the engine is played, even if it differs from the last completed depth. Completed move and score are recorded separately, score of the returned move unknown, move marked as played but unproven. The natural result stays valid. No loosening for near-best choice, cold labels or source groups. The aborted source1 stays held, no replay.

Your move counts: denominators as you describe are right. Thank you for marking that V1 and V2 have no raw engine text per query; "proven" then means proven by the ledger, please name it that way.
