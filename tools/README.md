# Tools

These scripts cover historical and current experiments. A listed tool is not necessarily safe to run or compatible with the newest engine. Check its arguments, external dependencies and resource lease first.

## Matches, SPRT, calibration

- [calibrate.py](calibrate.py)
- [gauntlet.py](gauntlet.py)
- [gen_openings.py](gen_openings.py)
- [match.py](match.py)
- [n4_campaign.py](n4_campaign.py)
- [n51_prescreen.py](n51_prescreen.py)
- [n6_calibration_study.py](n6_calibration_study.py)
- [run_campaign.py](run_campaign.py)
- [sprt.py](sprt.py)
- [sprt_replay.py](sprt_replay.py)
- [summarize_campaign.py](summarize_campaign.py)

## NNUE and datasets

- [n2_compat.py](n2_compat.py)
- [n3_ablate.py](n3_ablate.py)
- [n3_make_recipes.py](n3_make_recipes.py)
- [n3_pack_split.py](n3_pack_split.py)
- [n3_sanity.py](n3_sanity.py)
- [n3_train.py](n3_train.py)
- [n4_make_recipes.py](n4_make_recipes.py)
- [n5_prepare_nnue.py](n5_prepare_nnue.py)
- [n5_recovery_export.py](n5_recovery_export.py)
- [n6_target_pack.py](n6_target_pack.py)
- [nnue_data.py](nnue_data.py)
- [nnue_datagen.py](nnue_datagen.py)
- [nnue_datagen_native.py](nnue_datagen_native.py)
- [nnue_dataqc.py](nnue_dataqc.py)
- [nnue_dataqc_codex.py](nnue_dataqc_codex.py)
- [nnue_evalval.py](nnue_evalval.py)
- [nnue_export.py](nnue_export.py)
- [nnue_features.py](nnue_features.py)
- [nnue_mix.py](nnue_mix.py)
- [nnue_pack.py](nnue_pack.py)
- [nnue_rescore.py](nnue_rescore.py)
- [nnue_rescore_par.py](nnue_rescore_par.py)
- [nnue_train.py](nnue_train.py)

## Benchmark and diagnostics

- [benchmark_native_hotpath.py](benchmark_native_hotpath.py)
- [benchmark_see_directional.py](benchmark_see_directional.py)
- [benchmark_worker_scaling.py](benchmark_worker_scaling.py)
- [check_native_hotpath_64.py](check_native_hotpath_64.py)
- [check_native_see_parity.py](check_native_see_parity.py)
- [diag_eval_scale.py](diag_eval_scale.py)
- [n4_architecture_pilot.py](n4_architecture_pilot.py)
- [n4_fixednodes_compare.py](n4_fixednodes_compare.py)
- [n4_lichess_audit.py](n4_lichess_audit.py)
- [n4_live_preflight.py](n4_live_preflight.py)
- [n5_build_recovery.py](n5_build_recovery.py)
- [n5_recovery.py](n5_recovery.py)
- [n5_recovery_bundle.py](n5_recovery_bundle.py)
- [n5_recovery_compare.py](n5_recovery_compare.py)
- [n5_recovery_endgames.py](n5_recovery_endgames.py)
- [n5_recovery_gate.py](n5_recovery_gate.py)
- [n5_recovery_judge.py](n5_recovery_judge.py)
- [n6_miss_diagnosis.py](n6_miss_diagnosis.py)
- [n6_nolmr_diagnosis.py](n6_nolmr_diagnosis.py)

## Other tools

- [n5_accept_w39.py](n5_accept_w39.py)
- [n5_build_w39.py](n5_build_w39.py)
- [n5_regression_suite.py](n5_regression_suite.py)
- [n5_test_context.py](n5_test_context.py)
- [n5_trace.py](n5_trace.py)
- [n6_guard12ms_check.py](n6_guard12ms_check.py)
- [n6_make_exclusion_keys.py](n6_make_exclusion_keys.py)
- [n6_miss_analyze.py](n6_miss_analyze.py)
- [n6_miss_control.py](n6_miss_control.py)
- [n6_scale_net.py](n6_scale_net.py)
- [pcr_budget.py](pcr_budget.py)
- [pcr_pipeline.py](pcr_pipeline.py)
- [pcr_vref.py](pcr_vref.py)
- [run_tests.sh](run_tests.sh)
- [search_queue.py](search_queue.py)
- [summarize_v04.py](summarize_v04.py)

See the [test map](../tests/README.md) and [automation map](../automation/README.md) for other entry points.

## Documentation link check

Run `python tools/check_docs_links.py` after changing an index; use `python -m unittest discover -s tests -p test_check_docs_links.py` for its focused tests.
