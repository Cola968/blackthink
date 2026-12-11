# WDL ablation plan after H512 rejection

The published N5 progress report (2026-12-11b) reports H512 versus B1 at -98.1
Elo fixed nodes and -122.0 Elo at 3+0.03. Do not deploy H512. The scratch
H512 chain explicitly passes `--wdl-lambda 0`; this does not establish the
actual B1 checkpoint configuration. Keep B1 as frozen reference.

Use a common B1-compatible A2 H256 checkpoint (exact hash), a common own
pack with verified WDL coverage, and a common compatible training config.
The planner intentionally refuses missing known outcomes, mismatching pack
hashes, wrong architecture, shard-limited runs and existing output roots.
It only writes a JSON argument plan; it never launches training.

```powershell
python tools/n5_wdl_ablation_plan.py --pack <verified-own-pack> --audit <opening-audit.json> --init <B1-checkpoint.pt> --init-sha <known-sha256> --reference-config <compatible-run/config.json> --trainer <nnue_train.py> --python <python.exe> --output-root <new-run-root> --out <new-plan.json>
```

Defaults: 6 epochs, 1e-4 LR, seed 2, same batch/schedule/decay, A2 H256 QAT,
material buckets, SCReLU, three weights 0/0.15/0.25. Common LR and seed are
experimental values, not a proven optimum. Final checkpoints at equal epochs
are the comparison criterion. Do not compare validation losses directly
across distinct WDL targets. Run serially after D1-D6, own-label provenance,
checkpoint and exact trainer compatibility checks; never overlap GPU jobs.
Test same engine against lambda=0 control and B1 at fixed nodes and time,
paired openings, claim_draw=False. If WDL weight wins, replicate on another
seed before generalising. No external weights, labels or game analysis targets.

Seven planning tests pass (synthetic fixtures); no production training run
was performed. Together with the opening and data-audit tools, 21 tests pass.
