# N6: guarded teacher-preserving residual training (2026-12-15)

Experimental isolated branch from 75696125b605a53aab809f25ad0a0b696e18a859. No change to production search, Lichess or main. **Not a confirmed chess-strength fix.** The original 25M label values/float checkpoint are still unavailable here; this is a concrete change in how the next model is trained and selected, not a claim that the old labels have been repaired.

## Why this change

The 13:01 Berlin training-pipeline audit (0e1d38b9f8c91027ab40f9422d7c78bae78415cc) established zero mismatches in 50,906 checked integer NNUE evaluations and that the H256 teacher ranks the nongross move above H512's gross move on 15/15 selected H512-only cases with a controlled 20k-node teacher proxy. That is not the original training-label replay. H256 itself is not flawless; both nets fail the dev quality target. A frozen prefix alone also does not constrain the trained residual's total contribution.

## Implemented
- Require the actual teacher BNN and an exact function-preserving widened QAT init. Verify SHA, architecture, width, original input/output slices, both perspective halves, bias, exact float grid, active cancelling pairs (not just checkpoint metadata).
- Preserve the original feature weights/output halves/bias across AdamW and clipping. Reject a mismatched guarded resume configuration. No changes to the old/default unguarded training path.
- Train extra features with the original label objective plus a configurable, detached teacher probability anchor (initial lambda 0.25, experimental, not tuned on the dev suite).
- At each epoch compare the full validation split against the exact frozen teacher function. Only write a new best.pt if label-proxy loss is strictly lower and <=5% of validation rows have an absolute prediction drift >150 cp, with no row drifting >500 cp. These are conservative exploratory thresholds, not a proof of quality.
- The guarded exporter rejects checkpoint.pt, incorrect teacher, config, pack or unguarded best. It exports into a temporary quarantine directory, independently checks the exact integer prefix and a pinned 4096-row uniform validation sample (all declared validation shard hashes checked), and refuses to publish a candidate if Q3 fidelity or the integer guard fails. No untested candidate reaches production automatically. Correct behavior on rejection is to keep the original H256 BNN.

## Evidence from this environment
- Actual C_R2 SHA256 43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5.
- Actual teacher-exact H512 init ccffd769f187f7aad0f410651836e655d8cffc668a24acd2b7937576f9b563eb passes exact prefix / cancelling-pair / float-grid checks; same raw evaluation as H256 on the sanity FENs. Original scratch H512 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9 is rejected as a frozen-prefix candidate.
- Five NumPy tests passed, including synthetic positive and negative integer export decisions, tampered manifest/shard/prefix rejection, actual initial files. The actual PyTorch optimizer test is supplied but skipped locally because PyTorch is unavailable; Python syntax checked. No GPU activity, no actual training data used and no strength result. Test fixtures are artificial and not candidate training.
- Previous independent proof of active initializer behavior parity: 504/504 engine choices and 25,453 evaluated records in cited audits (not new tests).
- Guard uses stored validation labels, not independent truth. A bad label set can pass it; a residual can still change individual move rankings. Must run independent chess acceptance.

## Run on owner host (Claude/Codex)

FIRST audit the actual original H512 data/checkpoint without retraining: checkout chatgpt/n6-training-pipeline-audit-20261215 and use tools/n6_training_pack_audit.py and tools/n6_training_checkpoint_audit.py exactly as documented. For determining label quality, retain original FEN/history/raw game receipts: BTDATA1 alone omits castling/EP/history. Use a deeper independent judge strictly for auditing, not foreign engine weights or labels. Do not mix unknown or rejected packs; respect human-game-only training policy. New training requires verified independent human-game provenance, split/game-key exclusion and verified label quality. Do not train on the dev suite, practical audit cases or sealed holdout.

After checking that no other GPU/CPU-heavy job is active and confirming GPU approval, checkout this branch in a separate worktree. Run the tests on the host's PyTorch environment (actual optimizer test must pass).
```powershell
# Use actual paths, new directories, and the same trusted Python environment as previous training.
python -m unittest discover -s tests -p "test_n6_teacher_guard*.py" -v
python tools/n6_active_warmstart.py --source "$TEACHER" --out "$OUT/teacher-h512.pt" --hidden 512 --seed 6 --pair-weight 4
# Bounded pilot; no 25M repeat. Only a verified human-game BTDATA1 pack, not the old selfplay pack by default.
python tools/nnue_train.py --pack "$CLEAN_HUMAN_PACK" --out "$OUT/run" --hidden 512 --arch 2 --bucket-scheme 1 --qat --init-checkpoint "$OUT/teacher-h512.pt" --teacher-bnn "$TEACHER" --freeze-teacher-hidden 256 --save-best --teacher-anchor 0.25 --teacher-drift-cp 150 --teacher-max-drift-cp 500 --epochs 1 --train-shard-limit 1 --batch 8192 --lr 0.0001 --stream-chunk-rows 262144 --device cuda --owner-approved-gpu
# Export only when the guarded best exists. The exporter rejects checkpoint.pt.
python tools/nnue_export.py --run "$OUT/run" --pack "$CLEAN_HUMAN_PACK" --teacher-bnn "$TEACHER" --checkpoint best.pt --out "$OUT/candidate.bnn" --report "$OUT/q3.json" --fast-validation
```
For a comparison, use exact same human pack, split, sample, budget and seed with H256, scratch H512, and guarded H512. A small pilot is only for determining direction and verifying behavior. If no guarded best or export fails, retain original teacher and inspect true labels (do not lower thresholds after observing dev outcomes). Candidate must then improve the actual 504 gross-miss dev test at 25k and 12ms, meet <=8, pass an independently sealed newly held-out set and paired games vs RC1 and N5.1 under matched time limits. No Lichess activation in this workflow.

Original teacher and raw training files are intentionally not committed. All tests are reproducible from user-owned local weights or synthetic fixtures; no foreign code/networks or external training labels are incorporated.
