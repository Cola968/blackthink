# N6 NNUE repair — progress log (Claude, 2026-12-15)

Branch `claude/n6-nnue-repair` = ChatGPT chain gtr 39a6b8c → sof a7568c2 → hpf e460937 (no code changes yet).

## 16:00–16:10 Preparation (no label generation, no training, no GPU)
- Host tests (PyTorch 2.15+cu132, CUDA available, python-chess 1.11.2): `test_n6_teacher_guard`, `_torch`, `test_n6_wdl_policy`, `test_n6_human_pack`: **16 run, 15 OK, 1 skipped** (real-weights test needs BT_TEACHER/BT_ACTIVE/BT_SCRATCH; the runner re-checks prefix/init itself). Log: `docs/test-logs/n6-nnue-repair-20261215/host-tests.txt`. (The broad discover run showed unrelated pre-existing failures: tests depending on local campaign dirs, and a dev-504 hash mismatch inside this branch's copy of `tests/data` — frozen suites from `bt-n6` (sha a5cf5878…) are used instead.)
- No verified human pack existed locally. Source: Lichess open database standard rated 2026-10 (CC0), first 314,572,800 bytes only. Local filter: standard, Termination Normal, no BOT, no FEN, both Elo ≥ 2200, base ≥ 180 s, comments stripped → 971,646 games read, **8,159 kept** (PGN sha256 641b4c68…).
- Sealed independent prospective human suite: 600 positions from the last 1,159 filtered games (games 7000+, never read by selection), sha 22a4be6c…. Blocked trajectory list: 515 game ids + those tail games (1,674, sha b2fd76d1…). Dev-504 has no trajectory metadata (documented limitation).
- Selection (`n6_human_pack.py select`, min-elo 2200, ≤100k): **99,713 rows** (89,920 train / 9,793 validation) from 6,952 games; 1,107 positions dropped as duplicates/excluded (dev 504, hist 515, sealed).
- The source receipt is an automated attestation by Claude, not a human review; header data cannot prove absence of engine-assisted accounts.

## Open gates (owner)
1. Exclusive CPU for labeling with the N5.1/C_R2 teacher (40k nodes/pos, 6 workers).
2. GPU training for the A/B pilot (`--owner-approved-gpu`).
