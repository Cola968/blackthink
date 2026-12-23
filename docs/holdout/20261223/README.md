# Holdout exclusion manifest 2026-12-23 (version `bt-canon-1`)

**Coverage is PARTIAL:** only holdout data committed to GitHub. Known local-only sets are listed in `manifest.json` under `missing_local_holdouts`. A clean filter result is therefore not a full historical clearance.

## Contents

| File | Content | Entries |
|---|---|---:|
| `tierA-positions.u64` | declared holdouts and frozen suites (mandatory) | 1,716,696 canonical positions |
| `tierB-positions.u64` | diagnostic and match material used to judge candidates (recommended) | 766,983 |
| `tierA-opening-ends.u64` | end positions of holdout opening lines | 6,200 |
| `tier{A,B}-games.sha256` | game identities, `sha256(start FEN + "\n" + UCI moves)` | 12,753 / 6,177 |
| `manifest.json` | sources with ref, commit, git object id, counts, file hashes, missing sets | |

Every source is holdout; none has a train split. No raw positions, moves or results are stored here.

## Canonicalisation

Key = occupancy (u64 LE) + piece nibbles (BTDATA1 layout) + side to move; castling rights, en passant and clocks are ignored.
Canonical = smallest key among identity, colour flip, file mirror, both. Digest = first 8 bytes of SHA-256, little-endian u64; files sorted.
The file mirror is an exact network symmetry only for BT-A3; for A1/A2 it over-excludes, on purpose.

## Use

```
python -I tools/holdout_manifest.py filter --manifest docs/holdout/20261223 --in train-00000.btd --out clean-00000.btd --report r.json
```

`--tier A` for the mandatory set only; default `AB`. Recompute the pack manifest afterwards (`tools/kaggle_h512_ab.py` on `claude/research-nnue-20261223` does this).
For a 25-byte hex list in the `tools/n6_native_qc.py --exclude-keys` format, rebuild with `build --hex FILE` (about 0.5 GB, not committed).

## Rebuild

```
python -I tools/holdout_manifest.py build --repo . --out <dir>      # needs numpy, chess==1.11.2 and the source branches fetched
```

## Checked

Unit tests (`tests/test_holdout_manifest.py`, 6/6): key equals `nnue_pack.network_key`, the four symmetries agree with python-chess.
On the built files (tier A): all four variants of the 515 and 504 suites are excluded (2060/2060, 2016/2016); 0 of 2000 random control positions.
Positions of early opening plies from holdout games (including the start position) are excluded too.

## Reference configuration (identities only)

Primary performance reference per owner, no formal champion promotion: **MAX-A2**.

- Engine: `39f631be` (branch `claude/n7-overdrive-max`); UCI `PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1`, Threads 1, Hash 64
- Net Mirror AVG3 `.bnn` SHA-256 `49aef5912e8801ee738cb8a99f809ff11500dcd597244f4df16d8ccd036cdd22`; checkpoint `avg3.pt` `6848393f71e8fb7eb8db2d39cce7796a29751ea42fa979f5eff3a4535bd03e1f`
- BT-A3, H512, output-bucket scheme 1; export QA 255, QB 64, SCALE 400 (`docs/V0.5/CONTRACT.md`, `tools/nnue_export.py` on `claude/n6-nnue-repair`)
- Recipe: batch 16384, 20 epochs, lr 2e-4 (final ratio 0.1), lambda 0 (search score only), weight decay 0, seed 6, QAT, chunk shuffle 262144; mean of epochs 18-20
- **The weight files are only on the owner's PC (switched off); they cannot be transferred now.**

## Full re-check on the owner's PC

Owner decision 2026-12-23: packs and nets are `RESEARCH_ONLY` until this returns `PASS`. Run from a checkout of `claude/research-nnue-20261223` with the research packs and run directories copied under one folder:

```
py -I tools\holdout_recheck.py --scan D:\research --out recheck.json ^
  --local sealed600=<...\sealed_human_holdout_600.csv> ^
  --local exclude-keys=<...\gen2-run\exclude-keys.hex> ^
  --local positions512=<...\positions512.csv> ^
  --local label-set=<...\n7\label-quality\set.npy> ^
  --local testset-1223=<folder> --local openings=<folder> --local release-games=<folder> ^
  --absent unknown-local="<what was looked at>"
```

`PASS` (exit 0): no overlap and every required set covered. `OVERLAP` (2): clean the named packs with `holdout_manifest.py filter` against the local sets, retrain and re-evaluate the listed runs. `INCOMPLETE` (3): a set, pack or shard is missing; nothing is cleared. The report contains counts and hashes, no positions.
