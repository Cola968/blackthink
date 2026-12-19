# Test inventory

`CMakeLists.txt` controls which tests are registered with CTest. Some Python tests require PyTorch, NumPy and python-chess, and some C++ files are benchmark utilities rather than tests.

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j
ctest --test-dir build --output-on-failure
```

## C++ test programs and benchmarks

- [bench_nnue.cpp](bench_nnue.cpp)
- [bench_nnue_a2.cpp](bench_nnue_a2.cpp)
- [gen_testnet.cpp](gen_testnet.cpp)
- [nnue_testutil.hpp](nnue_testutil.hpp)
- [test_futility_check.cpp](test_futility_check.cpp)
- [test_hotpath_digest.cpp](test_hotpath_digest.cpp)
- [test_hotpath_tactical.cpp](test_hotpath_tactical.cpp)
- [test_hotpath_v5.cpp](test_hotpath_v5.cpp)
- [test_n5_recovery.cpp](test_n5_recovery.cpp)
- [test_n5_search_context.cpp](test_n5_search_context.cpp)
- [test_nnue.cpp](test_nnue.cpp)
- [test_nnue_fixed_update.cpp](test_nnue_fixed_update.cpp)
- [test_nnue_kb.cpp](test_nnue_kb.cpp)
- [test_perft.cpp](test_perft.cpp)
- [test_search.cpp](test_search.cpp)
- [test_see_directional.cpp](test_see_directional.cpp)
- [test_uci.cpp](test_uci.cpp)

## Python tests

- [test_fixednodes.py](test_fixednodes.py)
- [test_n4_campaign.py](test_n4_campaign.py)
- [test_n4_lichess_audit.py](test_n4_lichess_audit.py)
- [test_n4_live_preflight.py](test_n4_live_preflight.py)
- [test_nnue_data.py](test_nnue_data.py)
- [test_nnue_datagen_native.py](test_nnue_datagen_native.py)
- [test_nnue_features.py](test_nnue_features.py)
- [test_nnue_kb_train.py](test_nnue_kb_train.py)
- [test_nnue_mix.py](test_nnue_mix.py)
- [test_nnue_rescore.py](test_nnue_rescore.py)
- [test_nnue_teacher_native.py](test_nnue_teacher_native.py)
- [test_nnue_train.py](test_nnue_train.py)
- [test_see.py](test_see.py)
- [test_sprt.py](test_sprt.py)
- [test_tm07.py](test_tm07.py)

## Test fixtures

- [data/m1_penta_by_idx.json](data/m1_penta_by_idx.json)
- [data/n5-critical.txt](data/n5-critical.txt)
- [data/n5_recovery_504.csv](data/n5_recovery_504.csv)

[Historic test outputs](../docs/test-logs/README.md) remain unchanged.

## Documentation checker tests

`python -m unittest discover -s tests -p test_check_docs_links.py` validates the path checker independently of engine tests.
