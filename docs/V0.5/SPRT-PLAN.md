# SPRT comparison plan: first Blackthink NNUE vs. the accepted V0.4 build (prepared, nothing run)

No net exists yet; this plan fixes the procedure in advance so that the result cannot be shaped after the fact. All Elo values are relative
differences between Blackthink builds, one decimal, 95 % CI (`tools/sprt.py`). Binding rules: `docs/handover/V0.5-START.md` section 6.

## Preconditions (all must hold before the first game)
1. The V0.4 source is released (current state: preselected fallback `seeq` after `codex/review-v04`, `claude/blackthink-v0.4-seeq-rc` @ `916d339`, see `PROGRESS.md`); `claude/nnue-v05` contains exactly that source plus the NNUE additions and **all gates are rerun** on the final commit
   (`ctest` 7/7, ASan/UBSan, TSan, `test_nnue`, bench 5 of the NNUE build with `EvalFile` empty == bench 5 of the accepted build).
2. The net was trained from a manifest-hashed pack (`nnue_pack verify`), exported with the report of `tools/nnue_export.py` (float-vs-quantised error published, engine cross-check 0 mismatches),
   and its hash is recorded in `docs/V0.5/PROGRESS.md`. The owner has approved any GPU use.
3. Both binaries are built with the same compiler/flags on the machine that plays; `tools/sprt.py` measures at equal *time*, never equal nodes (NNUE costs NPS).
4. Codex's benchmarks are not running on the same machine (no overlapping load).

## Runs (template `docs/V0.5/sprt_manifest.template.json`, driver `tools/run_campaign.py`, restart-safe)
| Run | Candidate vs baseline | Openings | TC | H0 / H1 | Max pairs |
|---|---|---|---|---|---|
| N1 | NNUE (`EvalFile=<net>`) vs accepted V0.4 | `balanced_8ply.txt` | 3+0.03 | 0 / +10 Elo | 400 |
| N2 | same, replication | `balanced_8ply_confirm.txt` (fresh) | 3+0.03 | 0 / +10 | 400 |
| N3 | same | `balanced_8ply_confirm.txt` | 10+0.1 | 0 / +10 | 200 |
Rules: `--min-pairs 30`, alpha = beta = 0.05, sequential decision in opening order with latching (`SeqTest`), raw state/PGN/logs published under `docs/test-logs/v0.5/matches/`,
audited with `tools/sprt_replay.py`. **Adoption** needs N1 pass **and** N2 CI above 0 **and** no run with a regression; undecided is not a release; a net that loses is reported as such.
If a net is only better at long TC or only at short TC, that is reported as measured, not rounded.

## What this plan does not claim
No expected Elo. A first 768x128 net trained on a few million self-play positions may well be *weaker* than the tuned classical evaluation; the SPRT decides, and a negative result is a
valid result (it would send the work to more data, teacher labels (`nnue_rescore.py`), or a larger net, each again tested against its predecessor).

## Smoke check that the harness path works (done, not a strength test)
`tools/sprt.py` with `--cand-opt EvalFile=<random untrained net>` against the classical build: 6 pairs, 1+0.01, 0/0/12 (the garbage net loses, i.e. the net is really used), no time forfeit, no crash.
