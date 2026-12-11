# N5 external calibration — N4b-B1 (ec6316c build), 2026-12-11

**Local estimate, not an official CCRL rating.** Different hardware, 1 thread, Hash 128, 120+1, fastchess, 40 openings played with both colours (paired), CCRL Blitz
2026-12-05 anchor ratings (snapshot sha256 651281ef…). Tool: PR #40 `tools/n4_strong_calibrate.py` (paired logistic estimate, opening-cluster bootstrap, anchor-rating noise included).

| Anchor (CCRL Blitz ref) | valid pairs | score of B1 | performance vs this anchor |
|---|---|---|---|
| CT800 1.46 (2708) | 40 | 77.5 % | ≈ 2923 |
| MadChess 3.3 (2791) | 40 | 70.6 % | ≈ 2943 |
| Zurichess Neuchatel (2921) | 40 | 50.0 % | ≈ 2921 |
| DiscoCheck 5.2.1 (2930) | 40 | 56.9 % | ≈ 2978 |
| Supernova 2.4 (2679) | **7** | 85.7 % | ≈ 2990 (not usable, see below) |

**Estimate (four complete anchors): ≈ 2943 [95 % CI 2914 … 2973].** With Supernova's 7 pairs included: 2944 [2917 … 2971] — no difference.

## Deviations / limits (honest list)
* The tool's own gate reports `eligible: false`: Supernova delivered only 7 valid pairs of 40 (33 rounds ended "abandoned"; the engine stalled/disconnected in the first run and again in the `-recover` rerun;
  candidate_technical_losses = 0). The estimate above was therefore computed from the tool's own functions on the four complete anchors, not by the tool's gated path.
* Ordo itself was **not** run (no Ordo binary on this machine; the tool's Ordo call is only a single-anchor diagnostic and is skipped when `eligible` is false). The number is the paired logistic estimate.
* The Lichess bot was online during the run (bot engine processes present; other own jobs were paused), so CPU contention cannot be excluded; 1-thread engines at 120+1.
* Anchors are scattered 2708–2930 (CCRL Blitz); B1's scores are 50–78 %, i.e. the estimate is an interpolation inside/just above the anchor range, not an extrapolation. It says nothing about the 3,200 goal.
* This is the N4b-B1 starting point for all later Elo comparisons (internal SPRTs measure differences only).
