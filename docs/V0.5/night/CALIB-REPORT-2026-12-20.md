# Night calibration 2026-12-20 — full report (PRELIMINARY quick calibration)

Blackthink A11W (package exe SHA-256 `af5fc64c1bc429e48ba3198ec813bfa2ec00a8af1e6291ea941dd65210c3dbb6`, net `dbf0e5be384abd5a3a49522081229fffb179568844c9ac6e702e9939fe512734`; binary still reports `id name Blackthink 0.4`, search/net identical to the 0.6.0 build) vs 10 reference engines; 10+0.1, Threads=1, Hash 64 MB, concurrency 2, paired openings (both colours), 8-ply balanced openings, no ponder/book, night CPU limit 40 % (affinity CPUs 4-9), no GPU load.
Phase 1 (23:22-01:27, 5 engines x 50 pairs) and phase 2 (01:27-08:34, 5 other engines x 160 pairs: 100 main + two extra rounds of 20 pairs/engine, sizes fixed before start). **2100 valid games.**
Raw data: `gen2-run/calib-night500/*.state.jsonl|*.pgn`, `gen2-run/calib-night-b/*`; copies on branch `analysis/night-calibration-20261220`. Evaluation: `tools/n6_calib_eval.py` (seed fixed, 20000 bootstrap replicates), tables below are its unedited output; charts `calib-eval-2026-12-20/rel-elo-per-opponent.svg`, `running-estimate.svg`.

## 0. Summary (read this first)
- **Measured:** joint quick-test performance **R = 3318.65** on the scale of seven verified CCRL-Blitz reference ratings (Stash 33.0, Stash 30.0, Zangdar 2.30, Drofa 4.1.0, Princhess 0.19.0, Black Marlin 5.0, Cadie 2.1; 1800 games). Decimals are for reproducibility only.
- **Statistical uncertainty:** game sampling alone +/- 5.9 (1 sd), with reference uncertainty +/- 6.6. **But the per-opponent estimates disagree more than sampling allows** (sd 38.4 vs expected 18.6; Zangdar-based +59, Princhess-based -66 from the joint value). Treating the 7 opponents as a sample of opponent styles gives a realistic 1-sd of about **+/- 14.5** (38.4/sqrt 7), i.e. **roughly 3290 .. 3350 (95 %)**. The narrow intervals in section 2 below understate the true uncertainty; I recommend the wider one.
- **Hypotheses:** with the wider uncertainty, 3300 (z=+1.3) and 3350 (z=-2.2, borderline) are the compatible round values; 3250 and below (z>=+4.7) and 3400 are not compatible with the data. With the narrow sd only 3300 is near (p=0.005).
- **What this is NOT:** not a CCRL rating. It is performance in a self-run 10+0.1 gauntlet against engines whose CCRL-Blitz ratings (2'+1'' on an i7-4770K, CCRL pool, own hash/books/CPU settings) were taken as the scale. Differences that cannot be quantified here: time control (ours roughly 4x less time per move than the CCRL-equivalent), hardware, CCRL rating-pool effects, engine versions run (popcnt/avx2 builds), assumption that unsuffixed CCRL rows are 1 CPU (not stated on the page), assumption that "+/-" is a 95 % interval (page does not say; used only for reference-uncertainty propagation). A real CCRL rating of Blackthink may differ from 3319 by tens of Elo in either direction; no CCRL Elo is claimed.
- **Separate from strength-regression question:** relative results match the earlier internal results (A11W much stronger than Stash 30/25, at par with Stash 33, below Stash 37).

## 0b. Anomalies and stability
- **Drofa 4.1.0 lost 8 games on time** (`time_forfeit`, pairs 5,64,69,74,93,109,132,146; the baseline each time, 0 candidate forfeits). Counted as played (Blackthink wins). Dropping Drofa entirely changes R by -4.54 (table below), so the effect on the joint estimate is small. Cause not analysed (possible low-increment time-management weakness of that build); no Blackthink time losses, crashes or illegal moves occurred in 2100 games.
- **Colour:** Blackthink scores 57.33 % as White, 51.29 % as Black (normal White advantage; all colours/openings balanced by pairing).
- **Opponent heterogeneity:** see above; Princhess (MCTS engine) is the only reference against which Blackthink is below 50 % (-32.67 +/- 26 at 95 %) while its CCRL rating (3285) is similar to Zangdar's (against which Blackthink scores +89.90). Style-specific effects and the 10+0.1 time control are plausible reasons; not verified.
- **Running estimate** (section 2) falls from 3353 to 3319 mainly because opponents were played in blocks (the high Zangdar block came before Princhess/Black Marlin); it is not a time trend of the hardware or engine.
- **Excluded from the absolute estimate:** Stash 37.0 (CCRL 3419, above the 2950-3400 band; Blackthink -96.19 relative; adding it changes R by +0.21), Koivisto 8.0 (CCRL 3592, far above; score 8 %, saturated), Stash 25.0 (no CCRL row found). They are shown as relative results only.
- **Hardware/stability:** phase 1 (1483 samples): CPU mean 18.2 %, max 33.2 %; phase 2 (5059 samples): CPU mean 18.1 %, max 38.7 % (limit 40 % never exceeded for the 2-minute guard); GPU max 44.4 °C, max 29.1 W (single polling spikes, otherwise ~5 W), fan 0 %, GPU load max 11 %; no guard stops, no driver crashes, no restarts.

## Sources and hashes
CCRL values: official CCRL Blitz list, page dated 2026-12-12 (https://computerchess.org.uk/ccrl/404/rating_list_all.html), read verbatim twice (rows in `docs/V0.5/night/CALIB2-PREPARATION-2026-12-19.md`). Not mixed with CCRL 40/15 or the Stash community table.
Reference engine binaries (not redistributed). Release sources are the projects' official GitHub releases (phase 2) and the local benchmark folder (phase 1):

| engine | file | SHA-256 |
|---|---|---|
| stash-33 | stash-33.0-windows-x86_64-bmi2.exe | 5e5c31005f844cc8773fd81272b56ab8404765ac1cdb3b512d48fa05f26a21f5 |
| stash-37 | stash-37.0-windows-x86_64-bmi2.exe | 7cd0e8bb0bf48e819e4acf3fe9323a51e9e5b1813d073ff295d802fcd8fd7bb3 |
| stash-30 | stash-30.0-windows-x86_64-bmi2.exe | 83c8c9d4e64ebc5418410ea79e8ff06126d213bf705f9d95ca0bbe1240d7634d |
| stash-25 | stash-25.0-windows-x86_64-bmi2.exe | 6c77c620a7a6d9dd39562d1158b4f2fe0c65758e004b95289ccd78eed2791780 |
| koivisto-8.0 | Koivisto_8.0-x64-windows-avx2.exe | 1124553afd4fe0004ac15b9b9f3bde752e99f532ff77fd1755e52914a0c67ae6 |
| zangdar-2.30 | Zangdar-2.30-avx2.exe (Carbecq/Zangdar tag v2.30) | ae1c5f19903d21429112ef860c922f9e0ffa7c3da316ef1a7c37285c8c0f97ee |
| drofa-4.1.0 | Drofa_4.1.0_windows.zip (justNo4b/Drofa tag 4.1.0) | f44ef14872117ca8fea627c9ad6d242ca81a5289f540a00a59ccba0cdc3ef2cd |
| cadie-2.1 | Cadie_2.1_avx2.exe (mwyngaarden/Cadie tag v2.1) | b28276281dc57ea9334cce326e8a4b8681ac79659415d277de2ad94b45aa3d51 |
| blackmarlin-5.0 | blackmarlin-windows-popcnt-avx2.exe (jnlt3/blackmarlin tag 5.0) | 18e54ac51266d7c52ded74de5bc7c69d42d67b49919a72024bcb02cdee1142b1 |
| princhess-0.19.0 | princhess.exe (princesslana/princhess tag 0.19.0) | 8821816d04916e987f3c9ae0ca3f9eadd4bbac4052402c75d9e067dc9c53a3d8 |
| nalwald-18 | Nalwald-18-modern.exe (tsoj/Nalwald tag 18) | 193cb85d2e890d75009a460980e4c532bdd8c1327c7dfb3752bcdcb9f70e5a25 |

Licences of the downloaded engines: Zangdar MIT; Drofa, Black Marlin, Cadie, Princhess GPL-3.0 (executed locally only, not redistributed).

## Evaluation output (unedited, from n6_calib_eval.py)

## 1. Results per opponent (Blackthink A11W perspective)

| opponent | CCRL blitz ref (status) | games | W | D | L | score % | rel. Elo | 90 % CI | 95 % CI | 99 % CI | bootstrap sd | white % | black % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| stash-33 | 3273+/-14 (verbatim) | 100 | 26 | 52 | 22 | 52.00 | +13.90 | -27.85 .. +56.07 | -34.86 .. +63.23 | -52.51 .. +81.37 | 25.38 | 53.00 | 51.00 |
| stash-37 | not used: verbatim 3419+/-11 but OUTSIDE the 2950-3400 band (sensitivity only) | 100 | 14 | 45 | 41 | 36.50 | -96.19 | -138.99 .. -52.51 | -151.35 .. -45.42 | -168.40 .. -31.35 | 26.50 | 42.00 | 31.00 |
| stash-30 | 3153+/-16 (verbatim) | 100 | 60 | 30 | 10 | 75.00 | +190.85 | +138.99 .. +246.30 | +130.84 .. +263.42 | +107.54 .. +288.06 | 33.82 | 85.00 | 65.00 |
| stash-25 | not used: no value found (not in the part of the list read) | 100 | 83 | 15 | 2 | 90.50 | +391.57 | +330.23 .. +463.16 | +322.67 .. +494.03 | +301.33 .. +530.72 | 42.15 | 94.00 | 87.00 |
| koivisto-8.0 | not used: verbatim 3592+/-10 (1 CPU) but far OUTSIDE the band; score 8 % = saturated (sensitivity only) | 100 | 0 | 16 | 84 | 8.00 | -424.28 | -511.50 .. -354.50 | -530.72 .. -346.12 | -576.18 .. -322.67 | 47.96 | 11.00 | 5.00 |
| zangdar-2.30 | 3288+/-16 (verbatim) | 320 | 141 | 119 | 60 | 62.66 | +89.90 | +62.55 .. +117.16 | +58.08 .. +122.04 | +49.18 .. +133.19 | 16.48 | 64.06 | 61.25 |
| drofa-4.1.0 | 3287+/-10 (verbatim) | 320 | 116 | 136 | 68 | 57.50 | +52.51 | +29.38 .. +76.11 | +25.02 .. +80.68 | +16.30 .. +89.90 | 14.32 | 58.75 | 56.25 |
| cadie-2.1 | 3283+/-11 (verbatim) | 320 | 116 | 128 | 76 | 56.25 | +43.66 | +20.65 .. +65.92 | +17.39 .. +69.31 | +8.69 .. +78.40 | 13.61 | 57.19 | 55.31 |
| blackmarlin-5.0 | 3283+/-14 (verbatim) | 320 | 86 | 166 | 68 | 52.81 | +19.56 | -3.26 .. +42.56 | -6.52 .. +46.97 | -15.21 .. +54.74 | 13.58 | 58.13 | 47.50 |
| princhess-0.19.0 | 3285+/-14 (verbatim) | 320 | 66 | 158 | 96 | 45.31 | -32.67 | -54.74 .. -10.86 | -58.08 .. -6.52 | -65.92 .. +2.17 | 13.17 | 49.06 | 41.56 |

Rel. Elo = logistic Elo of the score against this opponent (no reference value needed). Decimal places are for reproducibility only; they are NOT measurement accuracy.

## 2. Joint estimate (verified CCRL-Blitz references only)

Opponents used: stash-33, stash-30, zangdar-2.30, drofa-4.1.0, princhess-0.19.0, blackmarlin-5.0, cadie-2.1  (games 1800)

**Joint ML estimate: R = 3318.65** (quick-test performance on CCRL-Blitz-scale references at 10+0.1; NOT a CCRL rating).

- sd from games only (pair bootstrap): 5.91; sd incl. reference uncertainty: 6.61
- 90 % CI: 3307.87 .. 3329.63
- 95 % CI: 3305.81 .. 3331.75
- 99 % CI: 3301.78 .. 3335.67

### Hypotheses (normal approximation with sd incl. reference uncertainty)

| H (Elo) | z | two-sided p | rel. likelihood exp(-z^2/2) |
|---|---|---|---|
| 3100 | +33.09 | 0.0000 | 0.0000 |
| 3150 | +25.52 | 0.0000 | 0.0000 |
| 3200 | +17.96 | 0.0000 | 0.0000 |
| 3250 | +10.39 | 0.0000 | 0.0000 |
| 3300 | +2.82 | 0.0048 | 0.0186 |
| 3350 | -4.74 | 0.0000 | 0.0000 |
| 3400 | -12.31 | 0.0000 | 0.0000 |

### Sensitivity: adding Stash 37.0 (verbatim 3419, outside the requested band)

- R with Stash 37 included: 3318.86 (+0.21 vs main)

### Sensitivity: leave one reference out

| removed | R | change |
|---|---|---|
| stash-33 | 3320.54 | +1.89 |
| stash-30 | 3317.49 | -1.16 |
| zangdar-2.30 | 3306.01 | -12.64 |
| drofa-4.1.0 | 3314.11 | -4.54 |
| princhess-0.19.0 | 3333.36 | +14.71 |
| blackmarlin-5.0 | 3322.19 | +3.54 |
| cadie-2.1 | 3316.90 | -1.75 |

### Stash family vs independent engines

- Stash family (verified: Stash 33): R = 3312.01 (games 200; engines stash-33, stash-30)
- independent engines: R = 3319.40 (games 1600; engines zangdar-2.30, drofa-4.1.0, princhess-0.19.0, blackmarlin-5.0, cadie-2.1)

### Running estimate (verified-reference games only, chronological, every 100 games)

| games | R |
|---|---|
| 100 | 3286.90 |
| 200 | 3312.01 |
| 300 | 3342.49 |
| 400 | 3342.91 |
| 500 | 3352.96 |
| 600 | 3348.77 |
| 700 | 3346.33 |
| 800 | 3347.29 |
| 900 | 3346.95 |
| 1000 | 3343.57 |
| 1100 | 3340.84 |
| 1200 | 3340.99 |
| 1300 | 3337.22 |
| 1400 | 3333.49 |
| 1500 | 3331.02 |
| 1600 | 3324.72 |
| 1700 | 3324.02 |
| 1800 | 3318.65 |

### Method comparison

- joint score-equation ML: 3318.65
- unweighted mean of per-engine absolute estimates: 3318.53
- game-weighted mean: 3319.30

### Consistency between references (systematic bias check)

| engine | per-engine abs. estimate | deviation from joint |
|---|---|---|
| stash-33 | 3286.90 | -31.75 |
| stash-30 | 3343.85 | +25.20 |
| zangdar-2.30 | 3377.90 | +59.25 |
| drofa-4.1.0 | 3339.51 | +20.86 |
| princhess-0.19.0 | 3252.33 | -66.32 |
| blackmarlin-5.0 | 3302.56 | -16.09 |
| cadie-2.1 | 3326.66 | +8.01 |

Spread between per-engine estimates: sd 38.38 vs mean per-engine sampling sd 18.62 (spread >> sampling sd => opponent-specific effects / style bias).

## 3. Colours and openings (all opponents)

- Blackthink as White: 57.33 % (1050 games); as Black: 51.29 % (1050 games)
- openings with >=3 pairs: weakest 5 (pair idx, mean pair score, n): 149:0.30(5), 86:0.35(5), 110:0.35(5), 111:0.35(5), 117:0.35(5)
- strongest 5: 121:0.75(5), 134:0.75(5), 64:0.80(5), 123:0.80(5), 144:0.85(5)

- pairs with a recorded forfeit/time loss/illegal move: 8
- valid games total: 2100

## 4. Pentanomial per opponent (0, 0.5, 1, 1.5, 2 pair points)

- stash-33: [2, 13, 19, 11, 5]
- stash-37: [10, 16, 15, 9, 0]
- stash-30: [2, 3, 5, 23, 17]
- stash-25: [0, 0, 2, 15, 33]
- koivisto-8.0: [36, 12, 2, 0, 0]
- zangdar-2.30: [11, 14, 51, 51, 33]
- drofa-4.1.0: [7, 25, 60, 49, 19]
- cadie-2.1: [6, 30, 55, 56, 13]
- blackmarlin-5.0: [10, 27, 70, 41, 12]
- princhess-0.19.0: [11, 50, 64, 28, 7]

## Final best estimate
- **Quick-test performance (measured here):** about **3320 on the CCRL-Blitz reference scale** (joint ML 3318.65), realistic uncertainty about +/- 30 (95 %) once opponent heterogeneity is respected; plausible range 3290 .. 3350.
- **Actual CCRL strength:** unknown. The test does not prove that CCRL would rate Blackthink 3320. It supports the statement that A11W plays at the level of the 3270-3290 engines (slightly above them in this setup) at 10+0.1 on this machine.
