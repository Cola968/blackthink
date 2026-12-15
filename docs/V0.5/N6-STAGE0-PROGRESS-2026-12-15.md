# N6 Stage 0 progress log (owner-approved 2026-12-15, up to 1M independent human positions)

Predeclared design (before any pilot label was seen):
- Source: Lichess 2026-07, first 3.8 GB (new month; not used by any earlier pack). Elo >= 2200 both, base >= 180 s, no BOT, comments stripped.
- Selection: game-ordered, ply >= 28, stride 3, not in check, previous move not capture/promotion, >= 2 legal moves, canonical (mirror) key not in 504 / 515 / sealed 600 / earlier packs / 512 study; games not in the blocked-trajectory list (14,034 hashes incl. all earlier pack games).
- Progressive labels: 40k for all; relabel at 400k if tactical best move or |score_40k| >= 150 (rule derived from the 63,840 paired training labels: relabels 50 %, covers 83 % of the squared 40k-vs-400k error mass). Final label = 400k if relabeled else 40k.
- Pilot gate (n6_scale_gate.py, automatic): relabel share 0.30-0.70; final accept rate >= 0.80; mate share <= 0.05; weighted MAE vs teacher-1M <= 20 cp and below 40k-only; MAE vs SF-1M not worse than 40k-only. Failure stops the chain for analysis.
- Learning curve: nested game-prefix train sets 64k / 250k / all (~900k) rows + one common validation file (20k rows). Same guarded H512 recipe as 2x2 (QAT, anchor 0.25, LR 3e-4, batch 2048); epochs 20 / 10 / 5 (predeclared; best guard-passing epoch exported). Both lambda 0 and 0.25 arms run by the runner.
- Evaluation: RC1 exe, nets swapped, 504 + 515 at 25k nodes and 12 ms, same invocation as baselines H512-25M and H256 C_R2. Strength tests only for a convincing candidate. No search change.

Log (appended during the night):
- 22:28 download complete (3.8 GB, zst sha 880c8542...), fast filter read 10,623,545 games, kept 140,000 (Elo >= 2200). First selection run failed (UTF-8 BOM in source-review.json written by PowerShell) - fixed, rerun (chainA2). No data affected.
- 22:40 selection running; owner delegated receipt issuance (2026-12-15) conditional on clean automatic checks. chainB: verify (splits, exclusions, pilot gate, byte reconcile) -> receipts -> train 64k/250k/all (epochs 20/10/5) -> 504 + 515 eval. All detached, below normal priority.
