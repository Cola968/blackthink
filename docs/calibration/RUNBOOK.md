# Blackthink independent reference calibration

Date: 2026-12-07. This branch is separate from Claude and main. No official CCRL rating is claimed. The anchors use the CCRL Blitz list dated 2026-12-05 (2 minutes + 1 second, adjusted to i7-4770K). Our quick 10+0.1 tournament is a different condition and the projected estimate is not directly comparable to an official rating; for stronger comparability also run 120+1 at a documented hardware adjustment.

## Source pool
The exact versions and numerical rows are in reference_pool.json. The source is https://computerchess.org.uk/404/ (list date 2026-12-05); the rating was found via indexed results, not an installed binary assumption. All six public repositories were cloned at their listed tags, compiled on Linux and successfully reached UCI. Older UCI ids are documented, not silently replaced; the source tag/commit and binary hash attest the build. The reference engines run as separate processes; no source or third-party binary is incorporated into Blackthink.

## Build the three frozen versions
Use a git clone with legitimate access. From the repository root (Linux/WSL):
```bash
git worktree add --detach ../bt-v02 e03650126bf68c7e7b45c2c18c9c4677a6a9f985
git worktree add --detach ../bt-v03 98bab263ea0f0c1b1daa7b5508c987594fe4063a
git worktree add --detach ../bt-v04-seeq 8b3ed66a83bcc50960bb40589b2a62865c8a02c1
for d in ../bt-v02 ../bt-v03 ../bt-v04-seeq; do
  cmake -S "$d" -B "$d/build" -DCMAKE_BUILD_TYPE=Release
  cmake --build "$d/build" -j2
  ctest --test-dir "$d/build" --output-on-failure
  "$d/build/blackthink" bench 5
done
```
Expected nodes: 1548873, 182023, 55472. V0.4-seeq is a frozen candidate after RFP and SEE quiescence pruning; it is not the final V0.4 or a release.
The source files were independently retrieved by exact commit and compiled with GCC C++20 -O3 -DNDEBUG -pthread; all three node counts reproduced. Full git clone of the private repository was denied in the shell, not circumvented: the authenticated GitHub connector provided the source files.

## Reference setup, pilot and main run

```bash
python3 -m pip install python-chess==1.999
python3 tools/build_references.py --out ../bt-reference-builds
python3 tests/test_calibration.py
```

The builder checks the exact git commits plus tracked-source cleanliness, compiles, probes UCI, and generates local ratings.json and opponents.json with binary hashes. It requires git, gcc, g++, make and python-chess; use Linux/WSL, not Windows-native PowerShell.

Create two disjoint unique opening sets from the existing file with a fixed seed:
```bash
python3 - <<'PY'
from pathlib import Path
import random
s=list(dict.fromkeys(x.strip() for x in Path("tools/openings/balanced_8ply.txt").read_text().splitlines() if x.strip() and not x.startswith("#")))
random.Random(20261207).shuffle(s)
Path("pilot-openings.txt").write_text("\\n".join(s[:10])+"\\n")
Path("main-openings.txt").write_text("\\n".join(s[10:])+"\\n")
PY
```
Run a pilot first to verify protocol, timing and opponent strength; use 10+0.1 or longer. Do not use pilot data for the main estimate.
```bash
python3 tools/gauntlet.py --blackthink v04-seeq="$(realpath ../bt-v04-seeq/build/blackthink)" --opponents ../bt-reference-builds/opponents.json --openings pilot-openings.txt --tc 10+0.1 --pairs 10 --concurrency 3 --out ../bt-rating-pilot
```
Pilot should identify at least five suitable opponents (not near 0 or 100% Blackthink score); if needed add more CCRL anchors with complete legal licence, exact tag/commit/version, verified rating and binary hash. Do not quietly drop games or weaken opponents. Time forfeits are recorded; investigate persistent forfeits before a main run.

Then use the chosen pool and the disjoint main openings:
```bash
python3 tools/gauntlet.py \
 --blackthink v02="$(realpath ../bt-v02/build/blackthink)" \
 --blackthink v03="$(realpath ../bt-v03/build/blackthink)" \
 --blackthink v04-seeq="$(realpath ../bt-v04-seeq/build/blackthink)" \
 --opponents ../bt-reference-builds/opponents.json --openings main-openings.txt \
 --tc 10+0.1 --pairs 30 --concurrency 3 --out ../bt-rating-main
python3 tools/calibrate.py --games ../bt-rating-main/games.jsonl --ratings ../bt-reference-builds/ratings.json
```
30 pairs x 6 opponents = 360 games/version, 1080 total. Run CPU-only; do not overlap benchmark or GPU tasks. Record host CPU, compiler, flags and clocks. Restart using precisely the same command/output dir; run one harness instance per directory. The harness saves each completed two-color pair atomically, rejects changed manifest settings or binaries, and regenerates games.jsonl and PGN from pair files. Calibration refuses incomplete games, duplicate colors, unmatched binary hashes, fewer than 100 games/version, fewer than 10 pairs/opponent, or fewer than five informative opponents/version. 95% intervals bootstrap paired opening indices and anchor rating error. They do not measure the cross-time-control/hardware systematic error.

Do not publish any number until these checks pass. The first number is an **experimental CCRL-Blitz-anchored estimate** with the tested commit and time control, not an official CCRL result.
