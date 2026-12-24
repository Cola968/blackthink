# N4b night run report (generated 2026-12-11 02:12 local/MEZ)

Status words: **measured** = produced tonight by this runner; **preliminary** = SPRT not finished. All Elo are internal paired-match differences vs the frozen N4 net (same engine binary), not Lichess/CCRL Elo.

## Rescoring
- {'chunks': 34, 'engine_sha256': '355ab3378d43cd4c82b55919cd34fc4a0d1b65784c317c83fe4281b538fe5fa3', 'finished': '2026-12-11 00:39:41.755695', 'hash_mb': 16, 'labelled': 1658133, 'net_sha256': 'f2a1afaa4a646ea7fb82253fcf739df46c3cc4bed052e522c620b616851b53d1', 'new_pos_per_s_this_session': 421.0, 'nodes': 40000, 'of': 34, 'workers': 12}

## Packs / gates
- pack: {'R': 496268, 'S': 1543236, 'finished': '2026-12-11 00:40:26.348462', 'stats': {'dup': 10, 'mate_dropped': 3727, 'opening': 0, 'r': 496268, 's': 1543236, 'teacher_over_1000cp_dropped': 111130, 'validation_overlap': 49}, 'train_rows': 2039504}
- QC: {'A': {'all_gates_pass': True, 'gates': {'D1_pack_verified_no_split_overlap': True, 'D2_no_opening_position_in_train': True, 'D3_labels_sane': True, 'D4_weak_buckets_reported_not_failed': True, 'D5_no_duplicates': True, 'D6_side_to_move_balance': True}, 'rc': 0}, 'B': {'all_gates_pass': True, 'gates': {'D1_pack_verified_no_split_overlap': True, 'D2_no_opening_position_in_train': True, 'D3_labels_sane': True, 'D4_weak_buckets_reported_not_failed': True, 'D5_no_duplicates': True, 'D6_side_to_move_balance': True}, 'rc': 0}, 'finished': '2026-12-11 00:41:27.198757', 'ok': True, 'sanityB_rc': 0}

## Training (6 epochs, warm start from N4 best.pt, 75 % rescored / 25 % replay)
- A1: epochs 6, val_loss (original-label validation, N4 final was 0.001514) [0.0015542166355322854, 0.0015513366243768603, 0.0015504861869457228, 0.0015514204602075673, 0.0015440551351984127, 0.0015452953416405662]
- A2: epochs 6, val_loss (original-label validation, N4 final was 0.001514) [0.0015526358067085577, 0.0015577027110289972, 0.0015514166161946122, 0.0015539684822899623, 0.0015453915955354939, 0.0015481032132792418]
- B1: epochs 6, val_loss (original-label validation, N4 final was 0.001514) [0.0018667907619064822, 0.001889187196565776, 0.0019218079841742956, 0.0019259785301617384, 0.0019173725315037866, 0.0019200397766446816]
- B2: epochs 6, val_loss (original-label validation, N4 final was 0.001514) [0.0018710699206266636, 0.0018891755946328016, 0.0019215397171016438, 0.0019076767680094677, 0.001914606555811206, 0.0019176615439320907]

## SPRT vs frozen N4 (H0 0 / H1 +5 Elo, alpha=beta=.05, claim_draw=False, no Syzygy, no pondering, paired openings balanced_8ply_confirm)
- A1-fixed100k: verdict: H0 accepted (FAIL)   wall time 897 s
  - pairs  640 games 1280  W/D/L 325/518/437  penta [86, 150, 232, 134, 38]  Elo -30.5 [-45.3, -15.7]  LLR -2.94 (-2.94, 2.94)  forfeits c/b 0/0
- A1-stc: verdict: INCONCLUSIVE   wall time 1827 s
  - pairs  600 games 1200  W/D/L 295/535/370  penta [56, 168, 208, 131, 37]  Elo -21.7 [-36.4, -7.1]  LLR -2.18 (-2.94, 2.94)  forfeits c/b 0/0
- A2-fixed100k: verdict: H0 accepted (FAIL)   wall time 1482 s
  - pairs 1100 games 2200  W/D/L 551/1012/637  penta [81, 302, 392, 272, 53]  Elo -13.6 [-23.9, -3.3]  LLR -2.92 (-2.94, 2.94)  forfeits c/b 0/0
- B1-fixed100k: verdict: H1 accepted (PASS)   wall time 195 s
  - pairs  140 games  280  W/D/L 134/110/36  penta [1, 12, 47, 48, 32]  Elo +127.0 [+97.0, +158.8]  LLR +3.13 (-2.94, 2.94)  forfeits c/b 0/0
- B1-stc: verdict: H1 accepted (PASS)   wall time 299 s
  - pairs   80 games  160  W/D/L 85/61/14  penta [0, 4, 24, 29, 23]  Elo +165.7 [+125.9, +210.0]  LLR +2.59 (-2.94, 2.94)  forfeits c/b 0/0
- B2-fixed100k: verdict: H1 accepted (PASS)   wall time 282 s
  - pairs  200 games  400  W/D/L 173/167/60  penta [4, 26, 61, 71, 38]  Elo +100.9 [+75.2, +127.8]  LLR +3.15 (-2.94, 2.94)  forfeits c/b 0/0

## Resources at report time
- free RAM 9.7 GiB, free disk 62 GiB

Arm A uses original labels on identical positions (control); B uses teacher labels. NPS: nets share one architecture, so NPS is expected unchanged; not separately measured tonight.
