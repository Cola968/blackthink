# N6 external calibration preparation — 2026-12-16

Status: preparation only. No engine builds, matches, or CCRL submission were started. CPU-slot confirmation is pending on issue #48; current local process visibility is incomplete.

## Champion to confirm

The latest published Gen2 report identifies H512-C4 as the best measured net so far:

- Engine source: `ce2c46a22b145a1c72c045e2d48e13d146b188cf`
- H512-C4 SHA-256: `94824f5d7e8322acb3deed78493249f14282961e67a72bb67243c117df7796a7`
- H512-25M baseline SHA-256: `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`
- Claude's C4-vs-baseline result: +65.0 Elo at the 100-pair decision point, H1, 200 games; this is not an independent Codex confirmation.
- The report also says Gen-2.1 self-play was running. C5 or later was not treated as a champion without a newer manifest, result report, and explicit resource handoff.

Before the first match, verify engine/net paths and hashes against the original package manifest and run a UCI identity/options handshake. A source build or net replacement invalidates the above result until requalified.

## Independent confirmation protocol

After Claude grants a named exclusive CPU slot:

1. Run C4 against H512-25M with the same engine binary, only changing `EvalFile`; 1 thread, 128 MB hash, Ponder=false, Move Overhead=0, identical openings and runner. Preserve the existing Gen2 opening set only for reproduction; use a distinct balanced set for the independent confirmation.
2. First run a short technical screen (fixed nodes, paired colors) to catch forfeits, illegal moves, missing networks, and option mismatches. Do not treat this as an Elo result.
3. Run a predeclared paired STC match with SPRT H0=0 Elo, H1=+25 Elo, alpha=beta=0.05, 1 thread, 3+0.03, fixed Hash and same CPU slot. Save PGNs, raw pair JSONL, LLR, W/D/L, forfeits, opening-set SHA, executable SHA, and both network SHAs. If no boundary is reached by the fixed game limit, report INCONCLUSIVE.
4. Only after a frozen champion is confirmed, evaluate one search switch at a time against that same champion using the existing search queue. Do not run SPSA until a discrete feature passes its pre-registered screen; SPSA is for parameter tuning, not feature-selection evidence.
5. Keep practical error reporting secondary to paired match strength: record per-move loss distributions on games actually played, but do not infer a general blunder rate from a small match sample.

No candidate is promoted automatically.

## Search-candidate order

Use the existing implementation and queue; do not port third-party code or copy constants:

1. Current champion confirmation.
2. `ContHist` (with the already active `HistGravity=1`).
3. `ContHist4` (cumulative on the successful `ContHist` setting; this only exposes an already allocated/updated four-ply context).
4. `CorrHist` independently, only if not excluded by current champion settings and prior results.
5. `NodeTM` in real clocked games only; `TM07` is not a default candidate given the prior negative quality result.
6. SPSA on a frozen finalist's numeric search parameters, then fresh paired confirmation at real time controls.

Do not mix timing candidates into fixed-node screens. Never run more than one CPU-intensive match campaign at a time.

## CCRL path and interpretation

CCRL's public 40/15 page reports the list computed on 2026-12-14 using BayesElo. At that snapshot, single-CPU anchors included Stash 37.0 (3372), Stash 36.0 (3336), and Ethereal 11.53 (3299); these are list anchors, not ratings transferable to this PC or to 10+0.1. The published 40/15 conditions use pondering off, a general opening book (up to 12 moves), 3–5-piece tablebases, and time calibrated to an Intel i7-4770K. CCRL notes that early ratings fluctuate and recommends consulting other lists.

A local pre-calibration should therefore use exact, hash-pinned versions of at least two open-source anchors in the 3,250–3,400 range, equal threads, equal hash, balanced paired openings, identical hardware and clocks, and full PGN preservation. Publish only direct-match estimates with their own time control and uncertainty; do not label them “CCRL Elo.”

CCRL's site says prospective testers should sign up in its forum and contact a member; it only accepts testers known to the community or vouched for by trusted members. This is a later submission prerequisite, not authorization to release or deploy Blackthink.

Primary sources:

- [CCRL 40/15 current list and downloads](https://computerchess.org.uk/4040/rating_list_all.html)
- [CCRL 40/15 testing conditions](https://computerchess.org.uk/4040/about.html)
- [CCRL joining information](https://computerchess.org.uk/index.html)
