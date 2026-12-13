# Start the N6 pilot without delay

Wait only for the already-running A0/B0 time tests to release CPU ownership;
do not start a duplicate test. Freeze the qualified N5.1 teacher engine/net
and build the native selfplay program with the **same search options** (verify
against UCI; not merely the same NNUE). Do not silently use archived N3 or N5
labels. Build the production net and evaluate real search flags before launch.

Run Python in the QA venv with numpy and python-chess. Use verified local paths,
SHA-256 values and the complete frozen holdout exclusions:

```powershell
python tools/n6_pilot5.py --engine PATH/bt_selfplay.exe --net PATH/N5.1-C_R2.bnn --expected-engine-sha VERIFIED_NATIVE_SHA --expected-net-sha VERIFIED_NNUE_SHA --root PATH/n6-native-pilot --out PATH/n6-pilot-output --exclude-keys PATH/frozen-exclusions.hex --workers 12 --profile spike-narrow --percent 15 --exclusive-cpu-confirmed --owner-approved-datagen
```

This starts with 5,000 raw train rows, independently replays up to 128 games,
then grows the same raw root to a 4.25M+ unique broad pool. It replays up to
512 games before packing. It can extend to an 8M raw train row pilot cap if
dedup yield is low. The cap is not authorization for 8M unique or 25M. It
measures actual unique output, not raw label throughput. No GPU or release
operation is started. Supply an approved matching targeted pack on the same
command with `--targeted PATH/target-pack --same-teacher-confirmed` to build
the exact 5M final mix (4.25M broad, 750k targeted). If unavailable, generate
the broad pool now and prepare 750k+ independent targeted rows with the same
teacher sequentially; do not substitute the old N5/WDL15 pool. If mixed
dedup removes too many rows, extend the deficient source, not duplicates.

After matching 5M pack, use the existing train-plan --stage 5000000 and actual
H512 warmstart from the matching frozen checkpoint. Run Q3, development and
independent blunder suite, and fair time-SPRT. On successful pilot approve 25M;
use same raw campaign root for same teacher/seed/profile geometry. At 25M,
compare H512/H768 on identical data. Only then authorize expansion to 100M.
If teacher changes, use a distinct root and explicit cohort experiment;
do not mutate a campaign hash or silently combine incompatible teachers.
Keep 504/515 evaluation cases out of all training.

Smoke tests verify exact mix, split, exclusion, provenance and early replay
failure stops. Real N5.1 Windows replay/throughput and strength remain pending.
