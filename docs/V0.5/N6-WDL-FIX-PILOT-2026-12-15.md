# N6: score-only guarded residual and matched WDL pilot
15 December 2026. Parent 0b596fb970930687efde82991bd4fb5236f7b0e4. Experimental branch only. No live engine modification, no GPU use or strength claim here.

## Implemented fix

- Guarded teacher-preserving residual now defaults to pure search-score supervision (lambda=0.0). Legacy unguarded training still defaults to .25; explicitly requested valid lambdas work unchanged. Reject nonfinite or out-of-range values before device initialization. Zero-WDL targets bypass the WDL mixture entirely.
- Continue to freeze exact C_R2 H256 prefix, both head halves and output bias with active cancelling H512 initialization; only additional channels train. Anchor .25 is a teacher drift penalty, NOT WDL lambda.
- At every guarded epoch and at integer export report both pure-score and .25-mixed MSE against the same validation records, regardless of selected objective. Do not compare the two different own-objective best-loss values as if they were the same metric. Guard selection and Q3 gates remain as in parent.
- Standalone integer guard CLI requires explicit lambda so its target matches the actual training config. Exporter passes the training config's lambda automatically.
- Added bounded runner: same teacher, pack, exact same H512 init, seed, first declared train shard (8192..1000000 records), one epoch, batch8192, LR 1e-4 ->1e-5, anchor .25, QAT, identical guard, only lambda differs (0 vs .25). Validates all shard hashes and source manifest, pins teacher and engine hash, dry-run by default, independent output directory, host tests, equal finished step/config check, exact guarded export and engine/Python parity. Rejected arms retained for comparison, never exported as approved. No auto release.
- The previous full-pack audit found 1,276,644 sign reversals (168,902 with abs score >=100cp) and H512 fits the mixed target better but raw teacher target worse. This justifies the experiment, not a promise of fewer blunders. WDL may benefit game-outcome prediction. Use independent chess adjudication.

## Source and execution gates

Owner policy: independent human games for **new training**. Locate an existing verified human-only pack; do not generate or train until authorized. Require original QC report and human-reviewed receipt with exact binding:
```json
{
  "pack_manifest_sha256": "<actual SHA-256>",
  "source_kind": "independent_human_games",
  "source": "<actual original dataset and provenance>",
  "license": "<verified rights>",
  "reviewer": "<actual reviewer>",
  "game_split_verified": true,
  "source_game_independence_verified": true,
  "holdout_exact_and_mirror_excluded": true,
  "label_qc_passed": true,
  "qc_report_sha256": "<actual original QC report SHA-256>"
}
```
Only set the flags after real evidence. This verifies attestation and hashes, not game-level independence by itself. If no verified human pack exists, stop and request decision. Existing historical 515 is exposed at one mirrored model key; use new sealed prospective holdout for release. No test cases or source trajectories in training.

### Host command (PowerShell, paths supplied by operator)

```powershell
python tools/n6_wdl_pilot.py --teacher "$TEACHER" --pack "$CLEAN_HUMAN_PACK" --engine "$RC1_ENGINE" --human-receipt "$REVIEW" --human-qc-report "$QC_REPORT" --out "$NEW_RUN"
```
Dry-run verifies data, prints frozen plan, writes nothing. After the owner grants GPU time and current CPU/GPU process inventory confirms exclusive resource handoff, append `--execute --owner-approved-gpu --exclusive-resources-confirmed`. Keep actual input files read-only. Same exact command is not a resume tool: use a new output directory if prior attempt exists; preserve evidence and inspect failure first.

Historical selfplay diagnostic **not authorized by this change**. If the owner explicitly grants a separate one-time diagnostic exception to the human-only policy, use the actual audited 25M pack (exact SHA d98ff8ffc709a694f76441ad072941676abcbee8fa02f97d62c9fc0036c9b02f) and replace both human receipt options with `--historical-selfplay-diagnostic`; execution additionally requires `--owner-approved-historical-selfplay`. Treat that comparison as diagnosis ONLY, not a new release candidate. Neither such permission nor a new GPU job is inferred or claimed here.

The first training shard is a bounded directional pilot, not a representative sample of all games or a controlled reconstruction of original scratch training. Whole validation split used. Both arms are sequential. A failed float/integer guard is a normal negative result. Do not loosen gates on the dev suite. If errors occur, preserve logs and stop.

## Verification

Local CPython 3.12 + NumPy: 11 tests collected, 9 passed, 2 explicitly skipped because PyTorch unavailable (actual optimizer frozen-prefix and target test). Existing actual teacher/active/scratch weights tested for exact prefix, cancelling init, float grid, rejection of scratch prefix, sanity FEN equality. New tests: default compatibility, invalid lambda, mixed vs pure objective behavior, dry-run matching, human receipt/QC report binding, corrupted shard rejection, scoped historical exception, same recipe enforcement. Syntax checks pass. No local or host training, no real pack supplied to this runner here. See test-log.txt. Host Torch tests both mandatory, plus fresh actual run and chess acceptance.

## Acceptance and handoff

Send comparison.json, plan.json, both metrics/config, Q3 reports (including rejects), selected shard hash/rows/steps, engine SHA and host test log. Evaluate candidates with original judge and identical binary/options at 25k and 12ms on 504 dev, historical 515 comparison, sealed independent set, and paired time-SPRT vs RC1 and N5.1. No automatic deployment. Aim <=8 gross each 504 budget and non-regression strength; a small pilot may be directionally useful without meeting final target. No Elo claims until measured.
