# Broad pilot to mixed 5M pack (separate finish step)

The existing Claude pilot chain returns after the broad pack if the
fresh targeted source does not exist. Codex awaits a separate acceptance
handoff with trained candidate, not merely broad raw rows. Do not start
this finish step until the broad campaign is finished and CPU released.
Do not restart the currently running broad campaign or change its teacher.

Read the exact teacher receipt and broad campaign/pack manifest. The
recorded match configuration is C_R2 according to Codex f86d76b, whereas
earlier Claude notes were ambiguous. The actual generated campaign's
net SHA must match the verified teacher receipt; never pick a network by
file name or switch current raw roots. The new native target40 build must
be verified as a driver-only change to the same teacher source and search.
Root tablebase/time-managed match and native datagen are not identical
search contexts; document known differences rather than claiming parity.

```powershell
python tools/n6_finish_pilot.py --broad-root PATH/ACTUAL-CAMPAIGN --broad-pack PATH/FINAL-BROAD-PACK --target-root PATH/FRESH-TARGET40-ROOT --out PATH/FINISH --engine PATH/NEW-TARGET40-EXE --net PATH/VERIFIED-TEACHER-BNN --exclude-keys PATH/FROZEN-EXCLUSIONS --expected-engine-sha NEW-VERIFIED-DRIVER-SHA --expected-net-sha ACTUAL-TEACHER-SHA --workers 16 --exclusive-cpu-confirmed --owner-approved-datagen --native-build-confirmed
```

Defaults: 5M unique training records, 85% broad/15% target, seed 991
(target independent of broad), 100k raw starting target, maximum requested
raw target 3M, extend according to *measured eligible* yield. Full shard
waves can slightly overshoot the cap. No silent extension past cap. The
source selection uses balanced category quotas and reports scarcity.
Replays each checked source prefix, deduplicates, excludes holdout keys,
reuses complete raw chunks and immutable snapshots, and mixes exactly
4.25M broad + 750k targeted rows. Final `DATA-READY.json` pins the pack;
it explicitly sets `cpu_release_confirmed=false`, `release_approved=false`.
It is NOT the Codex `N6-5M-HANDOFF.json`; GPU training and export still
need to happen, then the actual CPU-release handoff can be issued.

Smoke: 16 real archived-net target games independently replayed;
100-row train mix 85/15 (6/5/2/2 targeted category counts). Repeated
execution reused the same pack and receipt. No new production search,
no actual N5.1-trained candidate and no live-use claim. Run tests with
python-chess in the QA venv before a Windows production launch.
