# Night calibration 2026-12-18/19 – result and analysis (local, relative; NOT official Elo)

Frozen test version: Blackthink binary `s1-build/bt-s1-q.exe` (copy `blackthink-frozen.exe`) + net **h512-a10w** + `Singular=1`, Hash 64, 1 thread; hashes in `MANIFEST.json`. 10+0.1, max 4 games parallel, below-normal priority, no GPU job, paired openings (balanced_8ply), 2000 external games, 0 forfeits / illegal moves / timeouts / crashes. Nothing promoted, merged or released; A8F untouched.

## Confirmation steps (10+0.1, 150 pairs each, fixed sample)
- A10W vs A8F: **+23.2 [+3.2, +43.3]** (W/D/L 52/216/32) – confirmed at time control, CI barely above 0.
- Singular vs default on A10W: **+36.0 [+15.5, +56.8]** (59/213/28) – confirmed on this net.

## Honest limits
- **No absolute Elo is given.** Verified CCRL values for the exact opponent versions (Stash 20.0.1/21/25/30/33/37, Koivisto 8.0) were not obtainable; only different versions were found (Stash 21.2 2776, Stash 23.0 2871, Koivisto 4.0 3069). Fewer than 20 independent opponents exist locally (7 engines + 3 LLM engines without published rating; Stash versions share a code base). Older Stash 20.0.1 / 21 give 98 % (192/8/0 each, identical counts – coincidence not excluded; saturated, carry no information). Systematic uncertainty: TC 10+0.1 vs CCRL 40/15, hardware, 1 thread, openings, version mismatch of ratings. Internal SPRT Elo must not be added to these values.
- Phase analysis uses game length as a proxy only; tactical/positional/endgame classification would need engine-evaluated positions (not done).

## Per opponent (Blackthink perspective)

| Opponent | Games | W | D | L | Score % | Elo diff [95% CI] | White score | Black score | Crash/forfeit/other term. |
|---|---|---|---|---|---|---|---|---|---|
| fable-5.2 | 200 | 1 | 48 | 151 | 12.5 | -338 [-393, -294] | 0.15 | 0.10 | 0 |
| koivisto-8.0 | 200 | 0 | 29 | 171 | 7.2 | -443 [-519, -388] | 0.10 | 0.04 | 0 |
| opus-5.5 | 200 | 11 | 59 | 130 | 20.2 | -238 [-286, -197] | 0.25 | 0.15 | 0 |
| sonnet-5.5 | 200 | 17 | 88 | 95 | 30.5 | -143 [-181, -108] | 0.30 | 0.31 | 0 |
| stash-20.0.1 | 200 | 192 | 8 | 0 | 98.0 | +676 [+584, +876] | 0.99 | 0.97 | 0 |
| stash-21 | 200 | 192 | 8 | 0 | 98.0 | +676 [+584, +876] | 0.97 | 0.99 | 0 |
| stash-25 | 200 | 153 | 41 | 6 | 86.8 | +326 [+279, +387] | 0.90 | 0.83 | 0 |
| stash-30 | 200 | 102 | 81 | 17 | 71.2 | +158 [+121, +197] | 0.72 | 0.70 | 0 |
| stash-33 | 200 | 69 | 85 | 46 | 55.8 | +40 [+4, +77] | 0.60 | 0.52 | 0 |
| stash-37 | 200 | 16 | 99 | 85 | 32.8 | -125 [-160, -92] | 0.34 | 0.32 | 0 |

Total: 2000 games, W/D/L 753/546/701, pooled score Elo diff vs the mix of opponents +9 [-4, +22] (opponent-mix dependent, not an absolute rating).

## Reading
- Informative opponents (score 20–90 %): Stash 25 +326, Stash 30 +158, Stash 33 +40 [+4,+77], Stash 37 −125 [−160,−92], Sonnet −143, Opus −238, Fable −338, Koivisto 8.0 −443 [−519,−388] (7 % score).
- Blackthink sits between Stash 33 and Stash 37 here; Koivisto 8.0 is by far the hardest opponent. Earlier A8F vs Stash 37 was −182 (50 pairs, different sample); A10W+Singular is −125 here (consistent with an improvement, CIs overlap).
- Colour: Blackthink scores lower with Black against nearly every strong opponent (Koivisto 0.10 vs 0.04, Opus 0.25 vs 0.15, Stash 25 0.90 vs 0.83) – slight white/black asymmetry, normal for stronger opponents; no anomaly proven.
- Terminations: checkmates dominate; draws mostly threefold repetition (Stash 37 88, Stash 33 76, Stash 30 73). No crashes/illegal moves/timeouts.

## Improvement proposals (hypotheses, untested)
1. Koivisto/Fable-type opponents win by mating attacks: add game-play/tactical diagnostic positions (504/515 for A10W+Singular is still not run) before judging; this is the release gate anyway.
2. Many Stash draws by repetition: contempt/draw avoidance when ahead (test as isolated option, SPRT), since Blackthink scores 0.33 vs Stash 37 with 99 draws.
3. Further search work: Singular gave +36; next candidates BadCaptOrder, TTEval=2, Razor (each ~+13, confirmed singly on A8F) combined on A10W, validated one by one.
4. NNUE: Gen10 gave +23 (A10W vs A8F); continue generations with the same recipe, larger/more diverse data is the lever, not teacher budget.
5. Calibration: obtain verified CCRL 40/15 ratings for exact versions (owner/online list), then fit R_bt jointly; rerun with more independent mid-strength engines (3000–3400).

## Data
All PGNs, per-pair state files, logs, telemetry and manifest: `work/gen2-run/calib-night-20261218/` (not in git, large). Tools: `tools/n6_night_calib.py`, `tools/n6_night_report.py`.
