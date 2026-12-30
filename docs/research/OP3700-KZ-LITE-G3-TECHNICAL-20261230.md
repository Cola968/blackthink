# KZ-Lite frozen G3 prototype — actual technical and cost gates

Source frozen G3 commit 3c6515c83edc29e3c236db09362b1cdc30e7779f; separate private branch dot/nnue-kz-lite-g3-op3700-20261230. No A5 changes, no main, no training. Original handover exported with CRLF; normalized LF blob checks exact nnue.cpp 8c578a3a4288f0caf7f70747b14a58f7d584208e, nnue.hpp a8dd478aa67e4b23e572c46f6dfbdfc222129de3, evaluator.cpp f6db9268ff96e404496043e4cfdd19658737f6f9. Original UCI restored from handover build/uci-original.cpp. Materialize new isolated copy and replace only exact branch source files. Compiler invocation (CPU6 reserved, -j1 only):
```sh
ulimit -s 65536
taskset -c 6 g++ -std=c++20 -O3 -march=x86-64-v3 -DNDEBUG -pthread -Isrc tests/test_kz_lite.cpp src/position.cpp src/movegen.cpp -o test_kz_lite
taskset -c 6 ./test_kz_lite
taskset -c 6 g++ -std=c++20 -O3 -march=x86-64-v3 -DNDEBUG -pthread -Isrc src/{main,position,movegen,eval,search,see,tt,uci,nnue,sha256,evaluator}.cpp -o blackthink-kz
```
Actual compile EXIT0; binary SHA7463ab253c3f971f32a55b13b941f0c00dbe74877aa9770ea94674522089a674 before diagnostic force, final diagnostic SHA b8fa7cede6066ba3f3be257bae917f0a1c63912a4b30806c7fbcd82a9796df07 after commit bd63a608aafb21e8f458c5422e34c7cd3d475b01. C++ independent oracle edge/corner/NULL/castle/EP/promotion/undo tests PASS. Actual G3 zero migration exact seven NNUE evals and seven fixed-20k move, score, node, depth outputs. Base SHA73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1. Zero BTK1 SHAe4bde8d442f83928726ff0d1e0d711ffaec5bef3c4b822f44466bd213adbfcb4. Conversion preserves original payload and adds 18,432 zero bytes, recomputes payload SHA using BTK1 header. Runtime malformed SHA/truncation/NaN/out-of-bound aux weights 4/4 rejected; constructed nonzero synthetic network returns exact 100cp when one row active vs 0cp when absent, proving actual feature path. Loader rejects missing KZ IDs for active payload. Old net path never computes feature IDs. Diagnostic env BT_KZ_FORCE_ZERO_DIAGNOSTIC=1 sets active path at loader for zero BTK1 only; explicit opt-in, no normal effect. Python AST passed all source scripts; torch absent, hence trainer feature parity not executed. No training permission from this report.

## Actual randomized 18×200k four-mode synthetic cost
Same diagnostic binary, CPU6 one thread Hash64, 18 generated legal-prefix starts and per-position randomized mode order, source bench_kz_cost.py commit 7ac9e63dc376d7bd344068598362ac6d3ce8fe57. Each mode 18 fixed200k game searches; no other mode running simultaneously. A base BTN4, B zero BTK1 fast path, C forced zero full feature path, D synthetic uniform ±.01 aux weights (SHA0dd15a7cb2256439b8195ec9a3217c26ffa8bc7e8cbfb625515cd1f0b90ee738).
All A/B/C 18 paired move, score, completed depth and reported node telemetry exactly equal. A/B/C each 2,735,776 completed iteration reported nodes, D 2,671,519. D changed 1/18 best move, no causal speed estimate. Measured wall per search includes aborted iteration and Python overhead; engine NPS reports last completed iteration; noisy clock/host scheduling. Median paired throughput ratio using completed-node/wall versus A and 20,000 deterministic bootstrap over 18 starts (percentile median):
|mode|median engine NPS|median paired ratio|95% paired bootstrap|
|---|---:|---:|---:|
|A baseline|871,576|1|–|
|B zero skipped|835,148.5|0.99733|[0.95081,1.06332]|
|C forced zero|881,725.5|1.01249|[0.99807,1.05085]|
|D untrained small nonzero|906,839|0.92532|[0.80405,1.24048]|

This short measurement did not detect negative cost for the actual forced KZ feature branch at zero. It does NOT prove speedup or guarantee ≤5% cost for learned weights; D is not tree-identical and noisy. A/B/C all exact search telemetry -> forced KZ feature extraction/addition cost likely small in this bounded cohort. Repeat with longer controlled workload and actual trained candidate only after cleared labels. Baseline aggregate wall had outlier, prefer paired median and CI. No game strength measured.

All synthetic start+prefix keys **EVAL_ONLY**, no training or handing to Claude as training material. Exact 18 start key SHA95a05a31e7d164d69dcbdfd54950f19156a7372afaa32ec14d67e9868a63f6b4; prefix SHA388b79bb4e2ff7cd82fb3e6c35dcc47ab1e277947a57c21417c14c14127abdb7. Manifest SHA4262a9bb26c022e3a93a8034edfc79ee1b4ac9ebc4a4f7ac968778816ddd064f; raw results SHA5f4e60d98b54292b9149554a9ecdd839642df4cf6ebe9da39cef092613877e80; report SHA0b5b01e0ae1d454b36993b1f55837f3af9562bf8b8e137e045d06a889758080f; owner-only archived ZIP SHAafc82a8eb5778effe3d7cc542e659409d78130f84d910ae23fba649d3c3027b9, 15,265B (protected identities not in GitHub). Root informed to union exclusions.

## Next gate
Same own data, independently cleared holdout, G3 exact EMA12948 fresh optimizer. Existing A4 control trainer no architecture change, new train_kz.py with zero aux weights and clamp/manifest stamp. Own torch feature parity, exporter parity, same steps/seed/schedule then gameplay. The capacity match (geometry-only auxiliary) needs separate schema/magic, not silently replacing KZ semantics. Never treat gate JSON as itself proof of holdout. Missing historical holdouts still block actual training. No additional resource or cost. CPU6 released.
