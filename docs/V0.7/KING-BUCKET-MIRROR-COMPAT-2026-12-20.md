# King-bucket push candidate — BT-A3 mirror compatibility

- Base: Claude's `claude/n7-mirror` at `955ff5a2c5e17b795f6eaef93851672fc4a5d076`.
- Codex branch: `codex/n7-king-bucket-mirror-compat-20261220`.
- Implementation: `src/evaluator.cpp`, commit `51d3afb427ae6cdbad2b3f4bb7d57ea16d494d0a`.
- Tests: `tests/test_nnue_mirror.cpp`, commits `e638754be974dbf76237e7f18510f248983252fd` and `28d22927ae107d2e2233bcaec684fb7d65ea549a`.

The same snapshot-hoisting change is applied to BT-A3. The condition remains `ks_old.slot() != ks_new.slot()`; for mirrored nets the slot contains both the bucket and the mirror bit, so a king move crossing the d/e file boundary triggers a refresh even when the numeric king bucket stays the same. The test now specifically requires such a slot crossing for both colors and for queenside castling. It also checks promotion and en-passant accumulator updates, root restoration, and that non-crossing moves do not call the Finny refresh path.

This branch is a compatibility check only. It does not modify Claude's branch, any champion, or the release. Source and tests are **NOT RUN** because no CPU lease has been confirmed and no accessible current local checkout is available. There is no speed, parity, or strength result yet. When a lease is available, run the BT-A3 `nnue_kb` test and fixed-node parity before any speed measurement.
