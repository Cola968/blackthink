# Fresh targeted pool for the 5M mix

Keep the existing broad pilot uninterrupted. After CPU ownership is released,
produce a separate native warm40 campaign with the same frozen net, executable,
hash size and --teacher-param switches as broad, but a different seed
(e.g. 991 instead of 7). Use real native 40k score_cp labels. Reuse the
SCALE100 run/replay/pack commands and frozen exclusion keys. No N3 or historic
WDL15 raw labels are substituted. Start small to measure eligible yield, then
extend only until the target is met. Note warm40 costs more than narrow.
Do not start a parallel production job.

```powershell
python tools/n6_fresh_target.py --pack PATH/deep-qc-pack --campaign PATH/deep-raw/campaign.json --broad-campaign PATH/broad-raw/campaign.json --exclude PATH/exclusion-keys.hex --out PATH/fresh-target --train 850000 --val 90000 --exclusive-cpu-confirmed
```

850k selected train rows give some headroom for the exact 750k quota after
cross-source dedup. The selector keeps exact original BTDATA1 bytes and
weights fresh positions by general king pressure/quiet defence/conversion/draw
proxies (4:3:2:1, not quotas). It does not claim that these proxies identify
the objectively best defence or solve a move. It excludes unclassified
positions rather than duplicating rare ones. Category counts are reported.
Insufficient eligible data or cross-mix overlap is a real shortfall; extend
the source, not duplicates. The archived smoke fixture has ~36% eligible
train rows, not a production estimate. Actual yield needs local measurement.
No direct use of 504/515 FENs. Preserve source train/val split and original
native labels. The final mixer still checks teacher hashes, exact holdout
exclusions and all network identities across sources.

Run n6_pilot5.py with --targeted PATH/fresh-target --same-teacher-confirmed
using the same broad-root/options, or directly run n6_mix_packs.py with the
approved broad pack and target. Do not regenerate the broad data. If the
native teacher or search params differ, stop rather than mix.

Quality gate CLI now accepts new names such as N6_H512_5M and N6_H768_25M
rather than only A0/B0; A remains the baseline. This is just an interface
change, not a new release rule. No new CPU match or GPU job has been started.

Smoke: selected records preserve all 32 bytes, exact requested rows, source
split and checksums; reject wrong teacher and insufficient pool. Test uses
synthetic warm40 metadata over archived smoke labels, not a production
deep-label validation. Real production replay and strength remain pending.
