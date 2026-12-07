# NNUE teacher rescoring pilot

This research tool adds UCI search labels to the data exported by `tools/nnue_data.py`.
It is a separate stage, not a trainer, a change to the search, an accepted engine release,
or a claim of improved strength.

## Purpose

Generate cheap self-play or import legally usable positions in a separately audited pipeline,
then compare higher-quality teacher labels on the **same** position set.
The initial adapter consumes the existing self-play JSONL format only. A native Lc0
training-data converter or Bullet exporter is not implemented here.

- Each output row contains the exact original data plus a nested `teacher` object:
  `score_cp`, `mate`, `bestmove`, `nodes`, `depth`. Both scores are from the side
  to move. Mate is not converted to invented cp. The original game result is NOT changed.
- Input dataset verification, shard names/order, row equality, SHA-256 receipts
  and a final manifest protect split membership and provenance. The verifier does not
  independently establish the truth of a teacher's chess evaluation.
- A new UCI game is started per position, one UCI process per nonempty shard, one
  thread when supported, fixed node limit, Hash when supported, full strength when
  standard strength options are supported. Actual node/depth reports are retained.
  The FEN alone is used, not pre-FEN move/repetition history.
- A writer lock prevents concurrent mutation. Resume verifies completed shards;
  an interrupted shard without its receipt is regenerated. Keep the teacher binary,
  software versions and parameters unchanged. Never manually remove an active lock.
  After an interrupted process, remove a stale .writer directory only after verifying
  that no writer is alive.
- Do not use an output directory with an incomplete final manifest for training.
  Keep the two splits separate; do not tune on the frozen validation set.

## Local use

Requires existing python-chess dependency. Use a trusted **CPU UCI teacher with
embedded weights** (e.g. an exact Stockfish release or deeper Blackthink), not a GPU
engine. The supplied provenance and license strings must be verified by the operator;
they do not automatically establish legal permission or source-to-binary identity.
External weight files, custom teacher options and Lc0 GPU inference require additional
explicit asset hashes and integration; they are outside this pilot.

```text
python tools/nnue_rescore.py rescore --source own-data --out teacher-data --teacher /path/to/teacher --teacher-source "exact revision and binary origin" --teacher-license "reviewed terms" --nodes 10000 --hash-mb 16
python tools/nnue_rescore.py verify --source own-data --out teacher-data
```

Avoid overlapping training, datagen or strength benchmarks on the same resources.
Do not start a GPU job from this tool. Recommended next experiment: train two
otherwise identical networks, one on original labels and one on teacher labels.
Use the same split, training budget and architecture. Handle mate and null WDL
explicitly, document label scaling, and compare held-out loss and match Elo at two
time controls. No automatic promotion.

## Test evidence — 2026-12-07

Linux scratch environment, existing Python 3.12.16 / python-chess 1.11.2.
`BT_TEACHER` set to the prior Blackthink 0.4-dev offline binary
(SHA-256 `3ad15678d8b89a895686af8184568ab8d3b2befcfc807ab9295b217922732036`),
recorded in prior pilot as source b5d9e56b605897f1c95cf5612f11b1ba3825fe0f.
No GPU or external teacher was run.

- `python tests/test_nnue_rescore.py`: **4/4** passed, including real UCI inference,
  byte repeatability, interrupted shard regeneration, changed settings rejection,
  original row preservation, side-to-move score and corruption checks.
- Existing 56-row real self-play pilot (2,000 nodes) rescored twice at 10,000
  nodes, 16 MB hash, 8 shards: both output directories byte-identical; all
  56 labels verified. Original best move differs from teacher best move in
  19/56 rows; mean absolute centipawn score difference 33.3. These are
  descriptive pilot metrics, not predictive accuracy or Elo gains.
- Original pilot source manifest SHA-256:
  `78ace42aee0bd53811b5f7b54f38b4f62d2c9d1e725aaea54abd0607100ed6a6`.

The engine was not modified, no net was trained, and no release gate was passed.
