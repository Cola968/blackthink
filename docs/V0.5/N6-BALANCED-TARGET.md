# Balanced fresh deep target selection (experimental)

The 504-suite failure classes motivate a hypothesis, NOT a proven optimum:
40% quiet-defence proxy, 35% conversion proxy, 15% king-pressure proxy,
10% draw/endgame proxy within the 10–15% targeted part of the full pilot.
The remaining 85–90% is still broad selfplay. No historical test positions
are added and no old N3 label is introduced.

Use the existing target40 source, independent replay and deduplicated
pack, then run `n6_fresh_target.py` as previously documented, adding
`--balance-categories`. The default weighted selection remains unchanged.
Each category uses random priorities, without replacement, with bounded
memory. If a desired category is scarce, select all available in that
category up to its quota and redistribute only the missing rows in a
reproducible manner. The manifest exposes desired, available, selected,
shortfall and redistribution counts. Do not equate heuristic categories
with objectively proven tactical weaknesses. Do not wait blindly to hit
40% if the source cannot supply it within the pilot time budget.

`n6_mix_packs.py` now detects the balanced policy and recalculates the
quota after cross-source deduplication and holdout filtering. It reports
actual final training counts per target category. No duplicated record
is used to fill a missing quota. The full validation split is preserved;
its positions remain separate. Legacy weighted mixes are unchanged.

## Smoke evidence (archived N3 H512 net, not N5.1)

Independent native target40 pack: 581 training rows, 312 eligible, only 9
quiet-defence proxies. A 100-row sample changed as follows:

| Category | Weighted | Balanced |
|---|---:|---:|
| Quiet-defence proxy | 5 | 9 |
| Conversion proxy | 71 | 53 |
| King-pressure proxy | 16 | 23 |
| Draw/endgame proxy | 8 | 15 |

31 quiet-defence quota rows were unavailable and explicitly redistributed.
A separate 100-row integration mix with 15 targeted rows achieved actual
6/5/2/2 after deduplication. This does not predict production availability.
1,000 randomized integer quota checks and native-pack integrity tests passed.
Old selector and old mixer integration tests passed. No Elo or reduced
blunder claim. The actual pilot must compare candidate networks with the
frozen N5.1 teacher in independent time and holdout tests.
