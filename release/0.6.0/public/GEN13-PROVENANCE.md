# Gen13 c0 provenance (reconstruction 2026-12-20; own data only)

Net: blackthink.bnn = h512-a13c0, SHA-256 134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96. Trained 20 epochs (QAT, lr 2e-4, lambda 0, init from the Gen12 champion h512-a12c0 checkpoint), validation loss 0.00297, exported with Q3 fidelity check and engine cross-check. Source: gen2-run/auto/state.json, pack manifests, auto-train/export logs (kept privately).

Each generation: self-play games of Blackthink (search of the previous champion net as teacher, own labels) -> QC (duplicates and holdout positions excluded) -> pack -> training -> SPRT. Training pool of Gen13 (prev 4): packs 13, 12, 11, 10, 9 (own self-play data only). Pack 13: train.btd 11,330,669 rows sha256 084920664c917cb1..., validation.btd 1,274,935 rows.

| Gen | teacher (own net) | seed | variant | train rows | val rows | pack manifest sha256[:16] | winner |
|---|---|---|---|---|---|---|---|
| 5 | h512-c | 20261219 | 0 | ? | ? | 249a69eecaec09c8 | - |
| 6 | h512-a5 | 20261226 | 0 | 11309732 | 1263717 | 7a9754f8939f915b | h512-a6, h512-a6f |
| 7 | h512-a6f | 20261227 | 0 | 11427182 | 1276223 | 5e614aa2c16e3a04 | - |
| 8 | h512-a6f | 20261228 | 3 | 11460061 | 1275159 | ff477df16d5fa949 | h512-a8, h512-a8f |
| 9 | h512-a8f | 20261229 | 4 | 3145834 | 339406 | 39dcd83e41d098e1 | - |
| 10 | h512-a8f | 20261230 | 3 | 11394057 | 1281888 | 1f5d44fb27ffc12a | h512-a10w |
| 11 | h512-a10w | 20261231 | 1 | 11358151 | 1272973 | 2ad644d8861560ac | h512-a11w |
| 12 | h512-a11w | 20261232 | 1 | 11306116 | 1260305 | c0065080dcd885c3 | h512-a12c0 |
| 13 | h512-a12c0 | 20261233 | 0 | 11330669 | 1274935 | c32b61a095d4ba22 | h512-a13c0 |

Root of the chain: H512-25M (N5, own data, see docs/V0.5/N6-GEN2-RESULTS-2026-12-16.md) -> h512-c -> ... -> h512-a5. The N1-N5 lineage before h512-c is documented in the V0.5 docs (own self-play, no third-party nets); it was not re-audited file by file.
Excluded from training: sealed hold-out/audit positions (excluded-keys hash identical across generations). Stockfish and other engines: diagnostics only, never labels.
Release flag in manifest: release_approved=false, status quarantine-own-selfplay (training data are NOT part of the package).
