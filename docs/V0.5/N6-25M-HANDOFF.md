# N6 H512-25M handoff (2026-12-14)

Candidate: H512 BT-A2, from scratch, 25,108,039 unique train / 2,849,078 val rows (own teacher data: C_R2 43ee459a... + TM07/ThreatOrdering/ThreatLMR, native selfplay 813196dc...). 3 epochs, 4,596 steps, QAT, 75 % score / 25 % result. Val loss 0.007669 / 0.007130 / 0.006822 (5M pilot: 0.008187).

- Net: `h512-scratch-25m.bnn`, sha256 `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`
- Q3 fidelity max 1.0 cp (100k positions); engine cross-check 0 mismatches in 6 positions with the productive N5.1 engine; re-export byte-identical.
- Pack: 1,024,662 duplicates removed, 29 holdout-key rows excluded, replay of 512 games clean, shard hashes verified.
- CPU: released (no datagen/training/export/SPRT process of mine running). Raw root (32.6M raw rows) preserved; no scaling to 50M started.
- **No strength claim.** 504 suite (gross blunders <= 8/504 target), holdout and SPRT vs N5.1 are still open (Codex).

Machine-readable: `N6-25M-HANDOFF.json` (schema 2), `N6-25M-TRAINING-PROVENANCE.json`.
