# Guarded launch: actual tested N5.1 teacher -> pilot

The running Claude chain is separate. Do not start a second chain. In its
16:32 source, NET points to C_R2 regardless of what the successful combo
match used. The existing busy() also interprets empty WMI stdout as free,
even on errors, and its retry removes locks without proving ownership.
Do not use these behaviors as evidence of idle CPU or a qualified teacher.

The guarded launcher reads the ORIGINAL combo SPRT stdout and its JSONL
state, resolves the explicit candidate EvalFile (not the result filename),
checks frozen artifact hashes and independently replays the registered
H0=-10/H1=0 decision with the original sprt.py. H1 is noninferiority, not a
guarantee of >0 Elo gain. Original match cwd is required for relative paths.
Supply the actual archived engine hash and known frozen net hashes; a hash
computed from the current file alone cannot prove historical identity.
If both WDL15 and C_R2 hashes are supplied, the original match header chooses
the net and its actual hash must match one of the known frozen hashes.
Do not use the A0 test or an inconclusive C_R2-alone test for this launch.

SCALE100 now forwards all numeric candidate search options as --param,
including boolean flags converted to 0/1. Parameters are pinned in
campaign.json and changed parameters cannot reuse the same raw root.
The native engine still differs from UCI in budget, clock and root TB
handling; those UCI-only options are recorded, not silently equated.
Confirm native build/source and expected differences once; the fixed-node
soft profile must still pass the real pilot. Same bench alone is insufficient.

Example dry-run (no local load other than reading the match artifacts):

```powershell
python tools/n6_teacher_launch.py --match-log PATH/original-combo.log --state PATH/original-combo.jsonl --sprt-runner PATH/tools/sprt.py --match-cwd PATH/original-match-cwd --match-engine-sha ARCHIVED_COMBO_EXE_SHA --match-net-sha 62d46835cd935d89960fbf58a2490d967483f38a3ad76f0128b1fbb92ec0ea19 --match-net-sha 43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5 --native-engine PATH/bt_selfplay.exe --native-engine-sha VERIFIED_NATIVE_SHA --exclude-keys PATH/exclusion-keys.hex --root PATH/n6-campaigns --out PATH/n6-pilots --workers 12
```

After the dry-run, when the existing chain is stopped by its owner or has
completed and CPU ownership is verified, append
`--execute --exclusive-cpu-confirmed --native-build-confirmed`.
Do not kill unrelated processes or remove active/stale locks blindly.
The generated receipt pins actual match inputs, original runner/log/state,
native engine and search switches. Pilot5 creates a separate root per
net/native binary. The existing pilot has a 5M stage, independent replay,
holdout dedup and targeted-mix support; targeted-source generation, GPU
training and later scale gates are separate operations. No automated release.

Tests: synthetic match-log/state parser, artifact hash rejection, H1 gate,
parameter propagation, prior pilot stop-on-replay-failure and native smoke
data dedup. Live Windows combo artifacts are not available in this executor.
