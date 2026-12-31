# Audit of the game result byte (31.12.2026, night)
Three different things were stored in one byte or mixed up in words:
1. **real result**: the game was played to its end by the rules, or adjudicated from our own evaluation
2. **made-up result**: 'decided' positions got win/loss from the sign of the search score; no game exists
3. **unknown**: no result, but the byte said 1 = draw
A **search score of 0 cp** is none of these. It is a normal label (about 2 % of ordinary rows) and stays.

## Causes (generator, gen_main.cpp)
| kind | code | wrong value |
|---|---|---|
| w, weak-class games | `result` starts at 1; the game is cut below 15 men, the 1 remains | draw |
| t, search-tree positions | `wdl = 1` set as a placeholder | draw |
| d, decided positions | `wdl = score > 0 ? 2 : 0` | win or loss |
| r/s/e, length limit 400 plies | `result` stays 1 | draw (0.2 % of the rows, estimate from the log of every 200th game) |
The first two were noted as "byte not valid" when they were added on 30.12., but nothing enforced it.
A separate older fault, not a result fault: some t rows had score 0 from draw lines of the surrounding search (0.27 % -> 0.04 % with bt_gen11).

## Count (all .btd files below gen2-run, no sampling, 31.12. 00:14: 12,285 different files, 776,658,163 rows)
| source | rows | byte |
|---|---|---|
| decided, raw (data-decided) | 3,001,978 | made up |
| night run data4, w, at 00:14 | 3,049,925 (of which byte 1: 2,949,127) | unknown |
| night run data4, t, at 00:14 | 833,085 (all byte 1) | unknown |
| small generator tests | 30,361 w/t and 21,587 d | not for training |
Packs with decided rows: pack-new and pack-g3 (2,786,369 training rows, the same file), pack-g3 validation (150,554), pack-ft2 and pack-ft-decided (2,792,617 + 150,560 each). No other own pack contains such rows. No row anywhere had the byte 255 before.
**The running night production is affected** in its w and t rows and will be until 09:20. The search scores are valid. The byte is corrected when the files are merged; nothing is deleted, the raw files stay as they are.
Results of r/s/e rows (log of every 200th game, 230,323 rows): adjudicated win 58.9 %, adjudicated draw 23.6 %, by the rules 17.4 %, length limit 0.2 %. So most results come from our own evaluation late in the game. They are usable but not an independent truth. In older raw files the two cannot be told apart per row.

## Earlier nets (actual parameters from config files and logs)
- G3, thr12 and their whole line (a4-night -> ft2 -> g3 -> g3cont -> g3cont2; thr6/thr11 -> thr12/thr15 and so on): share of results **0.0**. The decided rows were in their packs, but only the search score was used. Not affected.
- Share 0.25: h256-*, h512-c*, p6, p16, a5 to a11 (plain and w variants, a10w and a11w 0.0), a16. Share 0.1: a12v3, a16v3. Share 0.2: a4s8-wdl20. Of these a5, a6 and a8 were champions of their time.
- Their data came from the older generator: played to the end by the rules, no adjudication; unfinished games were not allowed to deliver a single row (checked by its own verifier). The faulty kinds w, t, d did not exist yet (first d rows 28.12.); the count confirms no d row in those packs. Not affected.
- Result: no trained net has learned from a faulty result. The planned pilot ctl768-res15 (15 % results on pack-g3) would have been the first.

## Correction
- `wdl_rule.py`: one rule for all programs. Byte 0 1 2 real, 16 17 18 adjudicated (new), 255 unknown. `known()` is the mask, separate from the target.
- Generator bt_gen12: writes 255 for w, t, d, cut and length limit, 16-18 for adjudicated. Used from the next night on; not swapped into the running job.
- merge_g4.py, merge_data.py: set 255 in new packs, keep row and score, count the changes in the manifest.
- train_a4, train_thr, train_pk, xl, nnue_train_masked: result term only where the mask is true; otherwise the pure search score. For share 0 the loss is bit-identical to before.
- nnue_train_fast.py is a frozen original and stays unchanged (only used for reading in valcmp.py); it knows 255 but not the decided marker, so do not train with it.
- Tests `test_wdl.py gen | merge | train`: all passed (generator against its own log, both merge programs with seven kinds, five trainers, equal weights with unknown and made-up results).

## Lock
Every trainer refuses a result share above 0 (`WDL-RELEASED.json` missing; it also locks again when a guarded file changes). Release only when: (1) tests pass, (2) merged night data checked row by row, (3) Ram has checked rule and counts independently. Training from search scores is free. Exception to know: old trainers in other folders and branches have no lock.

## Independent review by Ram (31.12., night) - lock stays closed
| Finding | State 31.12. 08:44 |
|---|---|
| Adjudicated and natural results pooled in the Teacher XL exam | results decide nothing any more; reported for information only (xl/TEACHER-XL.md) |
| Interval of the exam counted resamples without a valid row as error 0 | fixed and tested in xl.py |
| Unknown rows recognised by file name; a renamed file slips through | merged packs carry byte 255; g4_build.py checks it after the merge. Open: provenance by checksum instead of name |
| Fifty-move and threefold draws stored as natural results although they need a claim | open: own code or stated claim rule |
| Release tied to programs, not to the data pack | open: must include pack checksum and result count |
Ram's own data: 4,963,727 rows checked against natural game ends, 0 mismatches (his report; not repeated by me).
