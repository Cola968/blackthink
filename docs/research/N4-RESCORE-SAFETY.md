# N4b teacher correctness
BTDATA1 omits castling, EP and clocks (and repetition history). Do not reconstruct
a position from 32-byte data for search labels. Replay retained own games or
use the verified FEN export; its full FEN retains rights/EP/clocks, not prior
repetition history. Keep that documented FEN-only teacher convention.
The existing packer emits 32-byte rows directly from the rescored FEN export.
Do not start a second incompatible native data format.

The pre-existing rescorer did not set EvalFile. On Blackthink that can silently
use classical evaluation. Both serial/parallel entry points now accept an
explicit net and verify the N4 hash, actual UCI load acknowledgement and
matching hash before/after each shard. For N4 always pass:
```
python tools/nnue_rescore_par.py --source VERIFIED_FEN_EXPORT --out NEW_TEACHER_DIR --teacher N4_FAST_EXE --teacher-net N4.bnn --require-n4 --teacher-source EXACT_OWN_COMMIT --teacher-license "Blackthink own engine and network" --nodes 8000 --workers 7
```
Then use nnue_pack.py pack --dataset ... --teacher ... --out ... (see CLI).
Do not overwrite old packs. Legacy explicit non-N4 runs remain compatible.
Require deterministic receipt checks and zero rejected labels.

25,008,047 x 8000 = 200.064 billion search nodes; even 4M aggregate NPS
means 13.89 hours excluding overhead. At 12000 nodes this is 20.84 h.
Measure a representative 10k-row pilot before budgeting shards; use measured
rows/s and separate GPU training budget. Do not mix 25M old and fresh rows
without game-level split/dedup audits D1–D6. Replays are selected by rows
with disjoint held-out games, not by the WDL target weight.
