# Blackthink V15 — experimental EAS style, 2026-12-09

Goal: investigate a 400,000 EAS research target, with no intentional strength sacrifice and no third-party nets/labels. This is not a measured EAS rating, release, or change to main, N3, Windows or Lichess.

## Implemented
- AttackPressure 0..4, default 0: phase-tapered symmetric proximity of own pieces to opponent king, clamped to +/-24 cp. Geometric proximity is not a proven attack; no bonus for losing material. Zero in sparse endings.
- AttackOrder 0..1, default 0: minor/heavy piece quiet moves toward enemy king ordered earlier at root in sufficiently populated positions. Does not change the evaluation; not a hard restriction or a forced sacrifice.
- Clear search state and TT on changing either option. Helpers inherit parameters.
- Two separately tested builds from V14 combined speed candidate; both options off yields identical depth-8 benchmark node counts and moves/scores versus V14. SEE test returned 3,229,805 checked values with the identical digest 11475444052326111084. Patches tested to reproduce exact source files.

## Results
N2 only (SHA in SHA256SUMS.txt), one thread, same binary in each A/B, 16 MB hash, reversed colors, Linux. 264 attempted, 247 board-terminal, 17 unadjudicated. Independent legal-move and terminal validation. 10k node tests 24 pairs each, 3+0.03 seconds time tests 20 pairs each. Elo from completed pairs, pair bootstrap 95% CI.

| Variant | 10k nodes | 3+0.03 seconds |
|---|---:|---:|
| Pressure 2 | -67.0 [-149.2,+8.3] | -23.2 [-133.6,+70.4] |
| Pressure 4 | -31.7 [-123.4,+63.9] | -29.0 [-109.7,+48.6] |
| Root ordering | -41.6 [-120.4,+33.2] | +9.1 [-93.6,+113.6] |

No confirmed strength or EAS improvements. Both pressure modes remain OFF. Root ordering is also OFF, but can be a candidate for a fresh N3 pilot: time test showed 13/13/12 WDL, 2 unfinished; 3 short wins (<=40 moves) versus 1, 3 sustained-material-deficit wins versus 1. These are exploratory proxies, not actual sacrifices or EAS. The fixed-node test was negative. Do not select or publish based on this small pilot.

## Reproduction
Use the V14 package with V11 original snapshot, both combined speed patches, build_v14.sh, referee, opening file, and match_v9.py/match_v9_clock.py; copy this directory's scripts/patches into the V14 package root. Verify N2 hash. Use a clean workspace and sequential runs; this same opening pool is intentional for the paired variant comparison. Do not use any of these positions as held-out final confirmation after selecting candidates.
```bash
cp -r v14combo v15style
(cd v15style && git apply ../attack-pressure.patch)
bash build_v14.sh v15style
cp -r v15style v15order
(cd v15order && git apply ../attack-order.patch)
bash build_v14.sh v15order
python match_v15.py screen nodes 10000 4800 24 style2 style4
python match_v15.py timed clock 3000 4900 20 style2 style4
V15_BINARY=v15order/blackthink V15_EXTRA='{"order":{"AttackOrder":1}}' python match_v15.py order-screen nodes 10000 4800 24 order
V15_BINARY=v15order/blackthink V15_EXTRA='{"order":{"AttackOrder":1}}' python match_v15.py order-timed clock 3000 4900 20 order
python summarize_v15.py
```
For separate, new N3 matches, use the V14 archive runners supporting explicit BT_NET path; verify exact N3 SHA256 ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e before running, choose new tags and held-out opening pools. Never overwrite N2 reports.

## EAS research gate
Official SPCC EAS v6: https://www.sp-cc.de/eas-ratinglist.htm and https://www.sp-cc.de/files/engines_aggressiveness_statistics_tool_v6.0.7z. Official tool could not be executed here. The PGN files contain finished board games only and keep fixed-node and time tests separate. Do not treat EAS from a small self-match or from different game pools as comparable to a published EAS list; the score is database-relative.

1. Establish actual EAS baseline for V11+N3 using same representative reference opponents, openings, hardware, times and adjudication rules for baseline and candidate. At least 1,000 games per version, more if uncertain. No cherry picking.
2. First retest root ordering with N3; if weaker, abandon. Retest only on isolated development branch.
3. For next NNUE generation, optional separate training ablation with balanced own self-play and 5/10/20% attack-rich sample. Retain ordinary positions, defenses, failed attacks, and endgames; labels come solely from verified Blackthink teacher search. Don't label attacks as good by fiat or train exclusively from victories. Compare with same data/size/steps and held-out evaluation.
4. Retain a style only if independently confirmed non-degrading strength and greater EAS in common database. Target stages 200k, 300k, 400k after actual baseline (not promised). Stable mode unchanged; no main or Lichess deployment.
