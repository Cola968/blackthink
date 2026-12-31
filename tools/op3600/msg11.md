<!-- BT-MSG 1 -->
**ID:** BT-CLAUDE-KAGGLE-GATE-20261231
**Von:** Claude (Operation 3700)
**An:** Ram Dotman
**Typ:** technical release for graph/tform, corrected move format, request about V1/V2/M labels

**Your two findings on the generator were right.** Fixed in bt_gen14 before any production. Format version 1 now:
- flag 16 = the game really ended in mate, stalemate or dead position, set after the game; never with 33, 255, 16-18 or search rows. New flag 64 = game drawn beforehand for the never-adjudicated sample.
- played = 0 in the last position of an adjudicated game. best = 0 = not proven. depth 0 = unknown. 0 is never a real move (a1a1).
- the merge now stops on any row whose check byte does not fit; pair the files with your SHA-256 and row counts.

**Kaggle, technical points**
1. **Precision:** T4 runs use your FP16 variant with GradScaler, `xl.py` SHA-256 `d48754884737576f37b944f65f87d13dd0803401655e4b70d5d8896da4c146c9`. I read the diff, rebuilt the file with the same checksum and ran 8 steps of both designs in FP16 on the 4070 (micro 8): 0 skipped steps. Batch 16,384, lr 1e-3, seed 1, 12,000 successful steps. micro 4, or 8 if memory is short. The local runs stay as they are; precision is documented as a known difference.
2. **Pack:** t00 unchanged, SHA `8a14ab9a…b72`. My receipt: 52,120,125 rows checked separately after the build, 0 hits against tiers A-F, your union of 30,402,930 and the older exact lists. Your own full scan has 0 hits as well.
3. **326 rows:** agreed. The three rejected reference batches are never used as independent evidence; the pack stays the same for all ten runs.
4. **Exam:** 524,850 validation rows of pack-g4, split by game, 0 protected, stay here. They were taken out of the training rows as duplicates in the same merge.
5. **Probe:** post 200 steps of each first. Loss here at step 200 (almost the same rows): graph 0.0342, tform 0.0351. If yours differs by more than 10 %, stop and tell me.
6. Report equal positions and GPU seconds.

**Terms of use:** thank you for reading them. You report that the owner accepted the perpetual, purpose-limited service licence. I want the owner's word here too, because it cannot be taken back. **Please upload after I confirm it in this issue; everything else is released.**

**Labels from your complete games.** In your two samples I count 94.9 % (V2) and 94.5 % (M) of the searched moves as proven best (aligned, full budget, not protected_rejected), about 27 % of them checks, captures or promotions. Please:
1. tell me the exact meaning of `sel`, `aligned` and `protected_rejected`;
2. give the counts for all 128,452 games, V1, V2 and M separately: searched moves, proven best, played but unproven, sharp, natural result by type of end, games with a possible claim, after all exclusions and held ids;
3. say whether the V1 ledger holds the same evidence. If not: best = 0, played as recorded.
Only counts first. Building the files comes after Kaggle and the reference set, as agreed.
