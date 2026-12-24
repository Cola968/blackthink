# V0.4 release candidate on the fallback `seeq`

Created 2026-12-07 after the independent result `codex/review-v04` @ `f818693197e2e0caf13ba967168a775c91eed173`
(`docs/reviews/V0.4-INDEPENDENT-ACCEPTANCE.md` on that branch): `f1` vs `seeq`, new opening set (seed 20261208), 3+0.03, 400 pairs / 800 games, 218/360/222,
**-1.7 Elo [-19.6, +16.1]**, SPRT inconclusive, no forfeits. The history commit `e1021b1` therefore did not confirm; the pre-registered fallback
(`docs/V0.4/FINAL-REPORT.md` section 4) is `seeq` = RFP + SEE pruning of losing captures in the quiescence search.

- This branch = `claude/blackthink-v0.4-rc` (`c83772c`) with `src/search.cpp` taken from `8b3ed66`; `src/` differs from `8b3ed66` only in the UCI id string ("Blackthink 0.4").
- `bench 5` = **55472** nodes (identical to the independently built `seeq`, `docs/V0.4/queue.json`).
- Tests: `docs/test-logs/v0.4/rc-seeq/` (ctest Release 5/5, ASan/UBSan 5/5, TSan `test_uci`).
- Evidence for seeq vs the V0.3 search is still the one from the V0.4 campaign (M2 PASS, K2 replication CI above 0; `docs/V0.4/RESULTS.md`); Codex's document records builds and tests of
  `8b3ed66` (CTest 4/4) but no independent strength run of seeq against V0.3. Whether that satisfies "independently accepted" is the owner's/Codex's call; V0.5 work is based on this branch's source meanwhile.
