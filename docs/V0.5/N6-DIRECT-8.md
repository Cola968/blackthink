# N6 direct route: eight gross errors

The strict development target is at most 8/504 gross errors at **both** 25k nodes and 12 ms (unchanged judge/definition, move overhead 0 for fixed-time measurements). No claim that this has been attained. The separately excluded 515 holdout and fair paired time matches remain required; report newly introduced errors and >=300 cp severity, not just totals. Never train on the test suites. No release or deployment is authorized by this document.

## Avoid an idle GPU while waiting for targeted data

The broad pilot had 4,873,840 unique training and 553,770 validation positions in the reported 19:18 status. If the targeted generation/finish chain is actually active, let it finish; do not start a competing process. The exact 85/15 DATA-READY path remains primary.

If the targeted source is genuinely blocked and the host is exclusive, use the existing verified broad pack as a **separate score-only experiment**. No new selfplay and no mixing in N3 labels. The launcher checks every existing shard against the manifest; explicitly pin the campaign, exclusions and manifest from the completed pack. Confirm the campaign's teacher options and independent replay receipt before execution. Use the actual teacher network from that campaign. The search executable used for export parity has its own independent hash (it is not the selfplay executable).

PowerShell (variables must be set using the actual completed local artifacts and their previously verified expected SHA-256 values):
```powershell
python tools/n6_train_active_pilot.py --broad-pack $broadPack --broad-campaign $campaign --exclude-keys $exclude --broad-manifest-sha $broadSha --broad-campaign-sha $campaignSha --exclude-keys-sha $excludeSha --teacher $teacherNet --teacher-sha $teacherSha --engine $exportExe --engine-sha $exeSha --out $newRun --hidden 512 --epochs 3 --wdl 0
```

Dry-run is default. Add `--execute --exclusive-cpu-confirmed --owner-approved-gpu` only with actual exclusive host access and authorized GPU use. The broad fallback is not the finished mixed 5M pack; its output is labeled accordingly. Keep all source packs untouched.

Use the active warmstart and Q3 export gate from the existing launcher. After export run the paired quality-gate and `n6_error_audit.py` for dev and independently verified holdout. The report now shows `strict_target_8` per budget, `strict_target_8_both`, and `strict_new_errors_le_2_both`; the latter is a separate guard, not an excuse to accept nine errors. Do not select based on the training loss alone. If the target is missed, retain the previous best confirmed engine; use the paired rescued/new/worsened rows to select a single follow-up (finish the targeted mix, or test a search candidate separately). Do not increase width or scale to 100M just because the gate failed.
