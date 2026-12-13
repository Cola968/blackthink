# N6: pure teacher labels + function-preserving H512 warm start

Separate branch; no N5/N5.1 source, ongoing CPU tests, model artifacts or deployment changed.
Two technical tasks addressed before spending more compute on NNUE experiments.

## N6-A0 — reuse the completed 2.25M raw teacher evaluations

`tools/n6_pure_relabel_pack.py` joins each raw worker label to the exact final
selection index and source train shard/row. It uses no N3 score, no downscaled
C/C_R2 label, and no old N3 validation labels. It preserves the original
board, side, historical WDL and game ID byte-for-byte; only bytes 24–25
(the signed STM centipawn label) change. An original N3 game result is not
a deep N5 label; use lambda=0 as the clean teacher-only primary arm. A
lambda=.15 sibling is a separate hypothesis, not a required extra run.
No additional searches and no full 22.5M-label replacement needed.

Required inputs: the original d2clean-v1 pack, **final** 2.25M selection.npz,
all completed raw JSONL worker results (not calibrated C/C_R2 packs),
run metadata, actual frozen teacher exe and net, their recorded SHA256s,
source manifest and selection SHA256s, and full 25-byte exclusion keys
for the 504 suite, original regressions, new prospective 515 suite, other
holdouts and openings. Use the actual raw side-to-move cp field in these
files; do not guess the field. Operator must verify teacher provenance,
rawness and score perspective against the campaign logs. A checksum alone
cannot prove how a supplied label was produced.

Example (paths/field are placeholders; copy actual campaign metadata):

```
python tools/n6_pure_relabel_pack.py --pack D2CLEAN_PACK --pack-sha ORIGINAL_MANIFEST_SHA --selection FINAL_SELECTION.npz --selection-sha FINAL_SELECTION_SHA --labels WORKER0.jsonl WORKER1.jsonl OTHER_WORKER_FILES --score-field ACTUAL_RAW_STM_CP_FIELD --teacher-engine N5_EXE --engine-sha TEACHER_EXE_SHA --teacher-net WDL15.bnn --net-sha TEACHER_NET_SHA --run-metadata RAW_RELABEL_REPORT.json --exclude-keys COMPLETE_EXCLUSION_KEYS.hex --out N6-A0-pure-pack
```

The output uses ordinary BTDATA1 trainer manifest/shard format. All indices
must appear exactly once, all source shard bytes and pinned artifacts are
checked, duplicate network identities and out-of-range/mate scores fail,
assessment overlaps are removed. A new deterministic 90/10 game split is
made **inside the original training population only**, avoiding shared
game IDs or network identities between A0 train/validation. This validation
is suitable for choosing an A0 checkpoint but is not certified unseen by
the parent network. Keep the independent 515-position acceptance fixture
and any external game gauntlet entirely separate. A 2.25M input will yield
approximately 2M train labels before exclusions, not 25M. Do not silently
treat the old N3 validation loss as a new teacher quality measure.

Test: actual small two-shard synthetic pack, randomized selection and
reverse-order label delivery; exact preservation of all non-score bytes;
game-level split, one forced holdout exclusion, bad hash, duplicate index
and missing result all tested. No production pack or training run claimed.

## N6-B0 — expand H256 to H512 without discarding the learned function

`tools/n6_widen_nnue.py` supports both own BTNN binaries and trusted
float32 own PyTorch checkpoints. Copies old feature/bias weights, and
preserves the ordering of both halves (side to move and other side) in
the output matrix. New feature neurons get deterministic small random
weights, new output weights initially zero. Thus initial integer
predictions are exactly preserved, but additional output weights can
receive gradients and activate the new capacity in training. Fresh
optimizer; no fake resume. Output files exclusive-create.

```
python tools/n6_widen_nnue.py --source WDL15.pt --out WDL15-H512-init.pt --hidden 512 --seed 6
python tools/n6_widen_nnue.py --source WDL15.bnn --out WDL15-H512-control.bnn --hidden 512 --seed 6
```

The binary is an **untrained control**, not an upgraded deployable net.
The checkpoint converter is not a float-to-BTNN exporter. Use the actual
trained float checkpoint and the existing QAT/Q3 export. Existing trainer
now rejects warm starts with a differing output-bucket scheme (previously
the scheme could change while weights retained their previous meaning).

Isolated Linux engine parity across the 504 + 515 FENs (1019 positions)
and up to 16 legal moves followed by undo per FEN, scalar/AVX2 and
incremental/full-refresh checks on every step:
* Synthetic BT-A2 H256 -> H512: **33,521 / 33,521 exact**.
* Archived BT-A1 H128 N3 -> H512: **33,521 / 33,521 exact**.
* Per run: 7 castlings, 7 en-passants, 75 promotions.
* 3 alternating Linux bench-8 passes with synthetic H256/H512:
  exact 5,313,154 nodes both widths, median NPS 1,674,489 vs 1,562,232
  (~6.7% slower on this host/fixture). Not a Ryzen 5700X forecast.
* NumPy converter determinism, output layout and checksum corruption tested.
* PyTorch absent on this isolated host: the included real checkpoint/gradient
  test skips here and must pass on the Windows training environment.
* Production WDL15/QAT bit parity, Q3, SPRT, external holdout and real
  strength remain to be tested. No H768: engine supports <=512 today.

## Order after N5.1 freezes and CPU/GPU scheduling permits

1. Produce A0 pure pack and check original run metadata. Audit independent
   assessments against all ancestor packs; validate hashes and exclusions.
2. Run `tests/test_n6_widen.py` in the actual PyTorch environment.
   Train H256 A0 on pure data, warm start WDL15, same BT-A2 scheme 1,
   QAT, batch 8192, LR 3e-5 to 3e-6, two epochs, lambda=0. Use new
   teacher-scale validation. Keep immutable WDL15 baseline.
3. Export with the existing Q3 workflow. Test A0 against WDL15 on both
   the 504 regression and independent untouched prospective holdout, and
   an equal-time match. No acceptance on training loss alone.
4. Only if A0 is promising, train H512 from the widened **same WDL15**
   checkpoint on the identical A0 pack and equal training steps.
   That isolates architecture from data and training budget. Validate
   real production widening control before starting. Compare H512 vs
   H256 in equal-time games as well as fixed-node tests; no claim that
   wider necessarily means stronger.
5. Freeze only the winner after full regression, noninferiority/strength
   and external calibration. No fixed 3200/3350/3450 Elo promised.

No Windows workload was started. Do not run these tasks while another
timed SPRT owns the CPU. This is N6 work only; N5.1 release decisions
remain based on its already-running acceptance tests.
