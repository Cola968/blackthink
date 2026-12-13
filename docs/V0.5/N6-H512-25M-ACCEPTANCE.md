# N6 H512 25M Acceptance Plan

Updated: 2026-12-13 21:07 CET  
Branch: `codex/n6-h512-25m-acceptance` (branched from `codex/n5-acceptance-w39`)  
Status: prepared only; no builds, engine tests, SPRTs, training, or data generation started by Codex.

## Resource and handoff gate

Claude owns CPU/GPU for the 25M data generation and H512 training. Codex will not start CPU-intensive work until Claude's final 25M handoff names the exclusive CPU release with an exact current timestamp. The handoff must pin all candidate paths and SHA-256 values, record the H512-compatible production engine and its effective UCI options, and contain the Q3, production-engine parity, training provenance, holdout-exclusion, and suite manifests. The old 5M handoff is not a substitute for this handoff.

The 25M handoff must establish that:

- The candidate engine loads the H512 network as H512 through UCI `EvalFile`, reaches `readyok`, and has the expected search and Syzygy options enabled.
- Q3 fidelity passed its recorded gate; the existing H512 Q3 report used `Q3_FID_max_abs_cp_le_1.1`.
- NNUE parity was checked with the actual H512-compatible production engine and the handed-off network. Pin the engine and network hashes in the parity report. A six-position check using a different pilot binary does not satisfy this gate.
- The 515-position holdout suite is the frozen prospective suite, and the 25M train/validation provenance proves its positions/keys and source games were excluded. Record the suite and exclusion-report hashes.
- The CPU release timestamp is current, and Claude confirms the data/training job is stopped or paused for the acceptance window.

If any handoff condition fails, record `BLOCKED` and return the CPU; do not start a partial test run.

## Preserved references

The H512 5M pilot is preserved unchanged as diagnostic history, not as the 25M candidate:

| Artifact | Path from workspace | SHA-256 |
|---|---|---|
| N5.1 frozen reference engine | `_references/N5.1-C_R2-449H1-2026-12-13/blackthink-n51.exe` | `5f101e9260f516e0de9bde658f3d76045801d3ead2be402bc7102dd670277410` |
| N5.1 frozen reference network | `_references/N5.1-C_R2-449H1-2026-12-13/C_R2-calibrated.bnn` | `43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5` |
| H512 5M network | `../n51-night-2026-12-12/n6pilot/runs/h512-scratch-5m.bnn` | `d952bc144613ed87e7f2ad0c744c49d88ab3fa7bd3cdc80fb702807e62c8913f` |
| H512 5M training manifest | `../n51-night-2026-12-12/n6pilot/handoff-h512-scratch-5m.json` | `823ca233223d54801bffbbe822054628a40799fa6802705fc5477c2417d07eb7` |
| H512 5M Q3/export report | `../n51-night-2026-12-12/n6pilot/runs/h512-scratch-5m-q3.json` | `8a2114df7e1c73f3ed700aa29ae6abedd0a1d89718328f2f5e5b1c64a512b52a` |
| 504-position diagnostic suite | `_n5-check/tests/data/n5_recovery_504.csv` | `34d56200d7bbaaa191011eb5a4b094e1dad84aefabb93f40abd02aae82a7d692` |
| Prospective holdout suite (515) | `../bt-n6/tests/data/n51_prospective_515.csv` | `4555d25df74f59a2ca18612dff17c7669fd95452a2740102f99bd28be0f5cc2c` |

The 5M H512 Q3 report records 100,000 export-fidelity positions (`max_abs_cp=1.0000801`, `mean_abs_cp=0.4993917`, `p99_abs_cp=0.9898163`). Its engine cross-check is only 0 mismatches in 6 positions using a different pilot binary. It is not production-engine parity, and the 5M net has not passed the 25M acceptance suites. Keep every 5M artifact byte-for-byte unchanged.

The N5.1 private-preview package remains staged and inactive. Its preview binary, C_R2 network, and preview config were hash-checked in this preparation:

- `blackthink-n51-preview.exe`: `3635c3be66ab2560833f0b0a903896ca475948617c7047fb7034352dbeb1b9ef`
- `C_R2-calibrated.bnn`: `43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5`
- `config.preview.yml`: `469fe80d1a4e78a92f2e5efc85b61cc1db8b3b93cd07264cc9b92515c2431e1d0`

No Lichess process was started; public play remains disabled. Starting the private Lordnissenmatt preview still requires safe positive process identity and an exclusive resource release.

## Acceptance sequence after the 25M handoff

1. **Pin artifacts and runtime.** Verify every handoff hash; capture CPU model, OS, compiler/build ID, engine SHA, H512 SHA, baseline SHA/network SHA, UCI options, Syzygy path/hash manifest, thread count, Hash, opening set, and process inventory. Use one engine thread for each suite search.
2. **Production NNUE parity.** Confirm the handed-off engine loads the expected H512 architecture/network. Run the reported export/engine parity comparison against this exact engine, network, and 25M training/export manifest. Preserve raw report and command. Do not rely on the 5M six-position pilot comparison.
3. **504-position suite at 25k nodes.** Use `_n5-check/tests/data/n5_recovery_504.csv` (504 unique FENs, categories in the CSV). Record per-position bestmove, score from side-to-move POV, depth, nodes, NPS, PV, and tablebase hits. Check legal bestmoves and `pv[0] == bestmove`.
4. **504-position suite at 12 ms.** Run the same 504 positions with the same engine, network, UCI options, one thread, and `Move Overhead=0`. Record actual elapsed time and NPS; do not combine this budget with fixed-node results.
5. **Independent holdout.** Evaluate all 515 unique rows in `n51_prospective_515.csv` at both budgets. Before scoring, verify the exact file hash and exclusion evidence against the 25M training manifest; check uniqueness and key/game-level non-overlap. If independence cannot be established, mark the holdout gate `BLOCKED`, not passed.
6. **Blunder counts.** Reuse `_n5-check/tools/n5_recovery_judge.py` and its existing reference-analysis rule, not a new judge. It compares each chosen move with a 100k-node reference; candidates with at least a 120 cp gap receive 500k-node verification. Existing gross-miss accounting requires a reference score of at least -150 cp and a verified loss of at least 150 cp. Report total gross misses, fixed misses, newly introduced misses, remaining misses, and per-category counts separately for the 25k and 12 ms runs. The gate is at most 8/504 for each budget; also report holdout counts separately without treating the 515 set as 504.
7. **NPS.** Derive median NPS from the 504 per-position records at each budget, and report nodes/depth and wall-time alongside it. Do not run a separate competing benchmark.
8. **Paired strength test vs N5.1.** Only after technical, parity, suite, and holdout checks pass, run the preplanned paired time-SPRT using frozen N5.1 reference hashes, balanced colors/openings, identical time control, one engine thread per game, and identical effective options wherever the two engines support them. Record W/D/L, LLR, Elo estimate and interval, pairs, forfeits, hardware/load conditions, and both engine/network hashes. Preserve the established two-day schedule; an undecided test is `INCONCLUSIVE`, never a pass. If the H512 engine cannot load the baseline net, document the engine-code difference and do not claim a pure network comparison.
9. **Return resources.** Stop only Codex-started work after the acceptance window and write an exact-time CPU handoff to Claude. No release, CCRL submission, or Lichess start is part of this acceptance.

## Existing tools and compatibility notes

- Suite source: `_n5-check/tests/data/n5_recovery_504.csv`.
- Existing 504 measurement code: `_n5-check/tools/n5_n51_combo_suite.py` and `_n5-check/tools/n5_n51_combo_time_suite.py`. These pin the older N5.1 combo engine and network paths/hashes; use them only after making a separate candidate-specific invocation or adapting their parameters. Never overwrite their saved output or the frozen package.
- Existing gross-miss judge: `_n5-check/tools/n5_recovery_judge.py`; reuse its already documented 100k/500k adjudication definition and per-category accounting.
- Existing N5.1 baseline: `_references/N5.1-C_R2-449H1-2026-12-13/blackthink-n51.exe` plus `C_R2-calibrated.bnn`; preserve both hashes in every match log.
- The committed H512 5M preview watcher is not started or changed by this preparation. No additional watcher or test automation was created.

## Later search-feature tests (not part of the H512 network gate)

Run only after the H512 network has passed the acceptance gates and Claude releases CPU. Use the same candidate binary, selected network, fixed openings, time control, and one-thread paired matches. Change one feature at a time; save complete UCI options and raw SPRT state.

| Candidate | Control | Feature setting | Notes |
|---|---|---|---|
| Correction History | All search candidate options off | `CorrHist=1` | Independent toggle. |
| Singular Extensions | All search candidate options off | `Singular=1` | Confirm `Excluded-Move` option/behavior is present in the pinned binary before testing. |
| Continuation History | `HistGravity=1`, `ContHist=0` | `HistGravity=1`, `ContHist=1` | Prior code review notes that continuation-history updates depend on `HistGravity`; `ContHist=1` alone is not a valid test. |

Do not combine these candidates, implement new search mechanisms, or run these SPRTs during Claude's generation/training window.

## Current status

- H512 5M network/report preserved and hashes checked; not substituted for H512 25M.
- H512 25M artifact and current CPU release handoff: pending Claude.
- 504 and holdout 25k/12 ms results: not run.
- Gross-miss totals and NPS for H512 25M: not measured.
- Paired strength comparison: not run.
- Preview: unchanged and inactive.
- `main`, release tags, CCRL submission: unchanged.
