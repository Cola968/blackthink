# Handover of the remaining V0.3 measurement runs to Codex (Windows)

Status: **prepared, not triggered.** The runs are still executed in the Linux cloud environment.
Use this handover only if the cloud stays unstable (repeated restarts) or Claude cannot finish them.
Never run the same run on both sides at once; Claude states in `docs/test-logs/v0.3/RESULTS.md`
or in the PR/branch notes when it hands a run over.

## What exists / what is left
Finished and published: A1–A6, B1–B4 (`docs/test-logs/v0.3/matches/`). Left at the time of writing:
`B_s5_vs_s4` (null move vs aspiration) and `B_s6_vs_s5` (LMR vs null move); see `campaign_manifest.json`.

## Rules (same as for every Blackthink measurement)
- Elo only as **relative** differences between Blackthink builds, one decimal, 95 % interval.
  No absolute or CCRL claims.
- A run is **never mixed across machines**: a handed-over run starts with an empty state file in a new
  output directory and is reported as its own Windows result (hardware, compiler, flags, TC recorded).
  It is not merged with Linux pairs and does not replace the Linux data; both are listed.
- Do not touch `main`; push results to a `codex/*` branch.

## 1. Build the binaries (identical sources, Release)
Commits (branch `claude/search-v03`): `s4=bed9c91`, `s5=06121e6`, `s6=6bdbba1` (s3 `d185d37` only if B4 is repeated).
```powershell
git worktree add ..\bt-s5 06121e6    # repeat for bed9c91 (s4) and 6bdbba1 (s6)
cmake -S ..\bt-s5 -B ..\bt-s5\build -DCMAKE_BUILD_TYPE=Release
cmake --build ..\bt-s5\build --config Release
mkdir C:\bt-bins; copy ..\bt-s5\build\Release\blackthink.exe C:\bt-bins\blackthink-s5.exe   # MSVC layout; MinGW: build\blackthink.exe
```
**Binary check (mandatory).** The search is deterministic, so the node count must match exactly
(`blackthink-<id>.exe bench 5`, line "Nodes searched"):

| id | commit | bench 5 nodes |
|---|---|---|
| s4 | `bed9c91` | 679818 |
| s5 | `06121e6` | 423482 |
| s6 | `6bdbba1` | 182023 |

A different value (compiler floating-point in the LMR table, or a wrong commit) means: stop and report.

## 2. Tools
Python 3.10+ with `pip install chess` (python-chess 1.x; the Linux runs used 2.0.0 — report your version).
No Stockfish is needed for the runs (only for regenerating openings; `tools/openings/balanced_8ply.txt` is committed).

## 3. Run (restart-safe)
```powershell
python tools\run_campaign.py docs\handover\campaign_manifest.json --bins C:\bt-bins --out results\windows-v0.3
```
Run it again after any interruption: finished runs are skipped, the interrupted run continues from
its state file (finished pairs are kept, pairs in flight are replayed; a truncated last line is dropped).
Conditions are fixed by the manifest: TC 3+0.03, concurrency 3, default Hash, one thread, the committed
openings in file order. Use a machine on which 3 games + the harness do not overload the CPU
(≥ 4 cores, no other heavy load); if you must change concurrency, say so in the result.

## 4. Verify and publish
```powershell
python tools\sprt_replay.py results\windows-v0.3          # audit: no duplicate games, penta/W-D-L recomputed from the raw data
python tools\summarize_campaign.py                         # only for the Linux layout; for Windows copy the table by hand
```
Publish on `codex/*`: the `.txt`, `.pgn`, `.state.jsonl` of each finished run plus a short
`docs/test-logs/v0.3/windows/README.md` with CPU model, OS, compiler + version, flags, python-chess version.

## 5. How to read the log
`final:` line = classic result of all finished pairs. `ordered-replay:` line = SPRT replayed in opening
order (first crossing of a bound decides); it is the reproducible sequential decision. If the two
disagree (as for B3 in the Linux campaign), report both and treat the ordered one as the decision.
