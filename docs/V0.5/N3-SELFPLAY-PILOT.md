# N3 teacher / mixture pilot — 2026-12-08

Status: technical pilot passed; N2 strength gate still open. No N3 training, GPU run, or official CCRL rating. No change to main or Claude branches. This branch is based on Claude strength commit 5a2ce6900493385eb67d78b3cf686db319348497; the implemented code is pinned at c0c3117d5d8b76285350716bddf9bb04d49f666c.

## Verified N2
The GitHub archive 07-training-and-matches.zip from codex/n2-data-2026-12-08 @ 6eca1f10655f03f6bcae6159cbbab82e002b3626 was downloaded and SHA-256 matched the archive manifest (0835026e109520ea397c30c6d832fd7e90ae438c6258674a38b05be08f605f02). Network SHA-256 9fe615fa94f1223695732da05c576895a416fb277692ac3a7d6e3cd286982b22. The UCI engine explicitly reported successful load (hidden 128). 

## New code
- Native bt_selfplay --eval-file loads a verified own NNUE once; fails on invalid network, never silently switches to HCE.
- Python generator accepts --eval-file, binds hash to configuration, checks UCI load, carries teacher through fallback. Native runner verifies the native load and binary provenance, validates existing game records before resuming. Existing classical defaults remain unchanged.
- nnue_mix.py verifies both packs and their dataset manifest hashes; requires distinct generation seeds and new teacher hash. Preserves split membership; namespaces game indices; prioritizes validation over any duplicate training row, excludes evaluation opening network keys, samples exact old/new training quotas deterministically without fabricating labels. Insufficient quota fails rather than padding; output is atomic.
- Six mixture unit tests and two real-engine teacher integration tests passed. Native vs UCI on actual N2: 10/10 equal game records; corrupt teacher rejected in both loaders; 100/100 completed games resumed with zero new games. Original classical bench 5: 55,472 nodes.
- Build: Debian g++ 14.2.0, C++20, -O3 -mavx2 -pthread. UCI SHA 986909220ee8d7f5e48156399c2bd52c2deadc5f4b151e92d0e4bb4c61c96884; native SHA 9856de7212a1fbdf3338ef28b343810e3acd37c35281b46d7a64b20e20d85105. Python 3.12.16, python-chess 1.11.2.

## Real pilot and mixture smoke
100 N2-vs-N2 self-play games, 4 CPU workers, seed 2026120803, 2,000 nodes, 8 random plies, stride 3, fixed hash 16 MiB, 300-ply limit. 16.9 seconds, zero native fallbacks. Export (excluding both balanced opening sets and the new independent openings): 2,438 accepted samples, 2,076 train / 362 validation, black-to-move fraction 0.4922; pack verified. Second run with published source hash matched all 100 game records except the provenance hash. This is throughput evidence from a small pilot, not a quality or strength claim. Archive all 100 games and stats: artifacts/n3-selfplay-pilot/pilot-games.tar.gz.b64 (decode then tar extract into empty directory; archive SHA-256 d7acaf9a34d4af8570f2c2e89204f98c020125541e1c37c206d62113bc5b39cf).

A separate 100-game classical-generation smoke (2,291 positions) and N2 pilot pack yielded a verified 2,000-row train mix (500 old smoke + 1,500 N2) and 637 validation positions. This is NOT the production N2 old pack. Attempt to retrieve the 31.96 MB original pack archive failed at the connector transport. Full pack remains on Codex's local PC / GitHub archive; no attempt to replace it with pilot data. Full D1-D6 QC and training require PyTorch; this environment has neither PyTorch nor an accessible RTX 4070.

## Independent supplementary N2 experiment (not Claude's timed SPRT)
Same UCI build for both opponents; N2 only on candidate side, all search feature flags off; 100 paired random 8-ply openings seed 2026120817, terminal positions disjoint from balanced_8ply and balanced_8ply_confirm; original training-pack overlap was not checked. Fixed 2,000 nodes per move, 4 match workers, no clock, 100 pairs fixed horizon, SPRT H0=0/H1=10, alpha=beta=.05, min pairs 30. Runner from codex/nnue-fixednodes-diagnostics (SHA-256 0c1f50f680967247f09b778b139e3ad16eb78a5b75dd19f65f0102c254a5f444).

**200 games: 90/36/74, +27.9 [-10.6,+67.1] relative Elo, LLR +0.59, 0 forfeits, INCONCLUSIVE.** No strength gate passed here. This is a positive point estimate, not evidence of an additional gain or absolute CCRL rating. Raw PGN, pair state, openings and log in docs/test-logs/v0.5/n3-selfplay-pilot/.

## Production next step
Await Claude's independent timed N2 confirmation and Codex WDL decision before scaling. Use a separate worktree of this branch, pin code and teacher hashes; do not change live PCR sources. Obtain original N2 pack and corresponding export manifest by verified archive extraction. After confirmation generate ~100k new accepted positions first with native teacher, odd stride and agreed label-depth/PCR budget, unique seed; run QC and controlled comparison. Choose the best validated WDL weight, not arbitrary 15-30%. Use the existing Codex warm-start trainer from codex/nnue-wdl-ablation (tools/nnue_train.py supports --init-checkpoint); freeze recipe and exact trainer commit, start optimizer fresh, use N2 best-export checkpoint and strict export parity. No overlapping GPU processes, no paid resources.

For a 5M total target, ~4.5M training rows at 20% old / 80% new requires 900k old and 3.6M new train rows plus held-out validation; 25% old would require 1.125M old train rows and exceed the existing 913,178 before dedup, so use 20% or reduce target if needed. A full 5M run is not approved by this technical pilot alone; wait for N2 gate and first small N3 comparison. Measure N3 against frozen N2 at fixed nodes and timed controls with disjoint openings and no overlapping performance tests. Never add relative Elo estimates from different matches.

Example mixing invocation (replace paths and target as appropriate):
```sh
python tools/nnue_mix.py --old OLD_PACK --new NEW_PACK \
  --old-manifest OLD_EXPORT_MANIFEST --new-manifest NEW_EXPORT_MANIFEST \
  --out MIXED_PACK --train-rows 4500000 --old-percent 20 \
  --exclude-openings OPENINGS_A --exclude-openings OPENINGS_B
python tools/nnue_pack.py verify --pack MIXED_PACK
```
