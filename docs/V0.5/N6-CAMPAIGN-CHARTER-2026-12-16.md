# N6 24-hour autonomous campaign - charter (owner decision 2026-12-16)

Owner decision: new development path (cheap own self-play, replaceable teacher, Elo as primary criterion). Order fixed by the owner: (1) finish Stage 0 and the Stockfish reference measurement as planned, (2) THEN the owner issues the release of compute (CPU windows, GPU RTX 4070) for an autonomous 24-hour campaign. **That second release has NOT been given yet.** Until it is: no self-play, no GPU training. Preparation without CPU/GPU load is allowed.

## Priorities (owner)
1. Cheap data: 2,000-5,000 nodes per move, after a short throughput + quality measurement (Step 0 of the Gen-2 plan).
2. H256 as first candidate, more epochs (checkpoints 3/8/15).
3. Teacher replaced regularly by nets that are proven stronger.
4. Strength (Elo / SPRT) is the primary criterion; the gross-blunder suites (504/515/sealed) stay as quality control and no longer decide research progress alone.
5. Systematic search tuning with SPRT/SPSA together with Codex (Codex owns search code and SPRT runs; I deliver nets/data).
6. Comparison with external reference engines.
Target: 3300+ Elo on a traceable comparison scale.

## Defined by me, to be confirmed by the owner with the compute release
- **Scale:** gauntlet vs engines with published CCRL Blitz ratings, single thread, equal hash, fixed time control (e.g. 2'+1" as in the public Sable gauntlet), >= 100-180 games per opponent, Elo = performance vs rated opponents; anchored on those published numbers, reported with confidence intervals and the caveat that the result is NOT a CCRL listing and that scales differ (a third party put another scale ~150 points higher). 3300+ is judged on this scale only; no claim is made before measurement.
- **Reference engines:** only as opponents (no use of their nets, data or labels); the exact list and binaries must be named by the owner/Codex (license/source of each executable recorded). Stockfish 19 stays judge/control and can be one opponent.
- **Baseline first:** the very first measurement of the campaign is the current best engine (RC1 / H512-25M) on that scale, so that 3300 is compared with a measured starting point (unknown today).
- **Generation cycle:** self-play (2-5k nodes, own net) -> exclusion QC (504/515/sealed/earlier packs, mirror keys, game-level split, byte reconciliation) -> H256 training (3/8/15 epochs) -> offline sanity (export <= 1.1 cp, parity, NPS) -> SPRT vs current best (Codex) -> H1 = new teacher; otherwise publish and analyse, no bigger run just because.
- **Hard stops stay:** no merge to main, no release, no Lichess switch, no CCRL submission, no acceptance-criteria change, no foreign nets/labels, no test data in training, work on claude/* branches, everything documented on GitHub, CPU windows coordinated with Codex, only my own processes stopped.
- **Open item:** re-use of the old 25M self-play pack - not approved; fresh data only unless the owner says yes.
- **Anti-drift rule (owner request):** each 6 hours of the campaign must end with a measured strength number or a published negative result, not a root-cause analysis; no step may consist only of diagnosing the blunder suites.
