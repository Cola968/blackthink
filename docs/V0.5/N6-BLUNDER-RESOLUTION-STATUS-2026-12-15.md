# N6 blunder-resolution status — 2026-12-15 16:00 MEZ

## Branch and scope

- Isolated branch: `codex/n6-blunder-resolution-20261215`, created from `claude/n6-correctness-rc`.
- No change to `main`, engine production package, H512 weights, tests/holdout data, Lichess, or training data.
- The workspace's local checkout is an unrelated, dirty `codex/v11-n3-integration` tree with no top-level `src/`. It was not switched, cleaned, staged, or used as the current N6 checkout.
- Reviewed the RC1 source snapshot and root `AGENTS.md`; no nested `AGENTS.md` exists in the isolated RC1 snapshot.
- Reviewed ChatGPT's pack/teacher audit, guarded residual and score-only pilot notes; Claude's actual pack audit; and the prior Codex RC1 BadCaptOrder=2 and completed-iteration Root History screens.

## Confirmed data/training evidence (not a chess-cause proof)

The reported full-pack audit binds the manifest/campaign/teacher receipt and reports 25,108,039 train plus 2,849,078 validation rows. The pack remains `quarantine-not-training-approved`, `release_approved=false`; the underlying historical pack is not authorized for another training run, and no verified independent human-game pack was supplied in this environment.

At the historical λ=.25 mixed objective, the audit counts 1,276,644 training targets (5.0846%) whose sign differs from the teacher-score target; 168,902 of those have |score| ≥ 100 cp and 59,776 have |score| ≥ 150 cp. In a 4,096-row uniform validation sample, H512 had about 80.96 cp MAE against teacher scores versus H256's 54.22 cp, while H512 fit the mixed target better (mixed sigmoid-MSE .00681 vs .00793; pure-score .00311 vs .00194). This establishes an objective/model-fit mismatch and arithmetic target reversals, but does not establish that WDL mixing caused any specific search blunder. The original model comparison also differed in width, initialization and training history. No re-training was started.

Guarded score-only and H256-to-H512 residual work remains preparatory: its report notes that actual PyTorch optimizer tests were skipped in that environment, the required new independent human pack was not supplied, and no strength evidence exists. No training candidate is promoted.

## Diagnostic correction prepared

The current RC1 source had a concrete diagnostic-only defect: `DiagNoLMR` was assigned inside the integer-LMR `else` branch, so it did not zero fractional LMR when `LmrFrac=1`. That made affected no-LMR ablations invalid, but did not change normal production search while the diagnostic option was off.

- Corrected on this branch in `src/search.cpp` (commit `45fcfe9d6da0ca4ed009c5475058ac7e99b62fca`): apply the zero-reduction override once after both integer/fractional rounding paths and before the search uses the reduction.
- Added a structural regression guard `tests/test_diag_no_lmr_fractional_source.py` (commit `6d3fb0c6e16d541d27f7ce7cbd9bff47cb3fa1f1`).
- The structural guard passed 1/1 against an isolated copy of the RC1 source with Python 3.12. The exact branch source was also checked directly at blob `532d161bc800ae36df79cf764b8b95ab6304b4dc`: the single `DiagNoLMR` override is after both integer/fractional branches and before ThreatLMR, so the diagnostic bypasses both reduction modes. This is still not a C++ build or runtime proof; the required compiled trace check remains open.
- No production search heuristic was changed by this patch. It only repairs the diagnostic ablation control.

Prior screens are retained as negatives: BadCaptOrder=2 stayed 24/504 with 3 rescues/3 new gross errors; completed-iteration Root History screened 22/504 from 24/504 but only 4 rescues/2 new errors (exact McNemar p=.6875), no holdout or strength test. Neither is adopted.

## Resource coordination / blocker

At 16:00 MEZ, read-only process inventory showed no `blackthink`, `blackthink-n51`, `fastchess`, `stockfish` or `clang++` processes, but 11 Python PIDs remained. WMI denied process command-line access, so those PIDs cannot be safely assigned to Codex, Claude, training, or another task. The RTX 4070 showed 3% utilization, 2029/12282 MiB and 7.28 W; this does not prove a handoff. Disk free space was unavailable through the sandbox APIs. Codex started no engine build, match, training, or data-generation job. A process-identification/exclusive-CPU request was committed on `claude/n51-night` at `44c174fa571c8534940cb2fdf1c23e70afa7bbce`.

## Next concrete steps

1. Obtain Claude's identification of the Python processes and an explicit short CPU release.
2. On that window, build the exact branch source and dynamically verify `LmrFrac=1 + DiagNoLMR=1` eliminates fractional reductions in a trace, while default settings reproduce the control.
3. Only then use the corrected ablation for a small, predeclared set of persistent quiet-reference misses; do not infer a production cause from move changes alone.
4. Proceed to the score-evaluation/search causal cross only if the matching H256/H512 networks and baseline binary hashes are actually available and authorized.
5. Do not start a new training run until an independently verified human pack, the required approval, and exclusive GPU/CPU resources exist.

## Frozen artifact spot-check (read only)

At 16:03 MEZ, local SHA-256 checks matched the previous reports:
- Original H512-25M network: `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`.
- RC1 control executable: `f5279ee346885f68059adec501cf76eecbf80024b2733f3ce31ff90dc7ae08e1`.
- Prior Root History candidate executable (not promoted): `27093c643c1897661364d8720dcd3c952d7306befd5ac62bdda9c9a032a53eea`.
- Frozen N5.1 C_R2 network: `43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5`.

The earlier disk query returned no usable value; a subsequent read-only .NET DriveInfo query reported C: 31.3 GB free and D: 567.0 GB free. No files were moved or changed. These spot checks verify artifact identity only; they do not repeat or extend the published games/quality results.

## Current decision

No blunder has yet been causally fixed in this turn. No candidate meets ≤8/504; RC1 remains reported at 24/504. The confirmed H512 +52.6 Elo result remains tied only to the frozen original H512-vs-N5.1 experiment. Release is not recommended.