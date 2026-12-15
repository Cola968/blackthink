# N6 human-pack final local reconciliation (15 December 2026)

Read-only audit to close the missing packed-byte and source-game replay evidence. No approval or training. The manifest/QC review at `d93faa6` is the input, not a fully independent re-execution. Use existing local originals; no new generation, scoring, or GPU job. Do not send the sealed 600 FENs or game trajectories to chat/GitHub.

From the isolated review checkout, use Claude's already configured Python environment (NumPy and python-chess). Set paths to the **actual original** files, not downloaded copies with altered line endings. On Windows PowerShell:

```powershell
python -m unittest discover -s tests -p "test_n6_human_pack_review.py" -v
python tools/n6_human_pack_review.py --selection "$SELECTION" --pack "$HUMAN_PACK" --source-pgn "$PGN" --source-review "$SOURCE_REVIEW" --exclude-csv "$DEV504" "$HIST515" "$SEALED_HOLDOUT" --exclude-game-hashes "$BLOCKED_GAMES" --sealed-holdout "$SEALED_HOLDOUT"
```

Save the actual aggregate JSON output and exit status; publish only aggregates, manifests/hashes and test logs. Reconcile all 69,159 expected BTD records with selection, accepted labels, original split, score, STM, WDL, game index and order; assert shard hashes and lengths; bind label/selection/QC receipts; replay source games from the exact filtered PGN, every selected position and legal quiet accepted move; independently replay the 600 sealed source positions and verify trajectory disjointness and key exclusions. This is a conservative data-integrity check, not an engine-strength claim. If it errors, stop, inspect the exact row/identity and fix genuine discrepancies, not the review gate.

Limitations: local Python here lacks python-chess and PyTorch. Four synthetic byte-reconciliation regression tests passed (normal, tampered score, missing/reordered labels, trailing record); actual source replay and real pack untested here. Run host tests on Claude's machine. Claude's **newer host log in ccec156** already says 16 tests, 15 OK, 1 skipped (real local weight paths), with both optimizer Torch checks and real PGN replay passing; do not cite the older three-skipped ChatGPT log as current. Run the real-weight case with the actual local paths if it has not been checked by the runner. Original archive-to-filtered-PGN provenance is still an operator review; the script verifies the exact filtered PGN and selection against each other, not the original compressed source extraction. Source review cannot prove absence of engine assistance. Dev-504 has no trajectory metadata, historical 515 hash convention not verified. The deeper same-teacher check tests stability, not truth. A separate independent reference-label QC can use only a prospective control sample, not generate training labels. Thirty steps per arm is directional, not a final strength assessment.

After local aggregate evidence and owner review, the original A/B runner can be dry-run with a genuinely confirmed receipt. Do not require the signed-receipt dry-run as a prerequisite to the very signature it requires; do not circumvent it. No human receipt is created by this utility, and nothing auto-approves a pilot or release.
