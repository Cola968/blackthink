# NNUE scaling campaign 2026-12-20 (Claude: architecture/training/selfplay/resources; Codex: search)

Rule: short tests are screening only; no strength claim without independent SPRT + time-control test. Gen14 c0 = unchanged control. 0.6.0 frozen.

## 1. Inventory (verified in code 2026-12-20 13:00)
| Feature | State | Facts | Effort / consequence |
|---|---|---|---|
| SCReLU (N7-F) | PRESENT | H512 BT-A2/A3 use SCReLU, QAT grids, overflow bound check in loader | nothing to do; parity already checked by export cross-check |
| 8 king buckets (A2) / mirrored (A3=N7-A) | PRESENT | A3 buckets = 4 rank pairs x 2 file pairs of mirrored king; warm start A2->A3 exists (`nnue_train.py`) | N7-A done, needs confirmation |
| Output buckets | PARTIAL | 8 buckets fixed (`BUCKETS=8`, scheme 1 = non-pawn material/8) | N7-B 4 buckets: train 4 tied weight sets, export as 8 (pairs identical) -> NO C++ change, no format change. 8-bucket alternatives (e.g. other material split) = new scheme id needs C++ (small) |
| King buckets 4 (N7-C) | MISSING (cheap) | same tying trick: merge rank pairs -> 4 groups exported into the 8-bucket layout, no C++ change | python only; fewer parameters, same speed |
| Hidden width H768/H1024 (N7-D/E) | PRESENT in engine (`MAX_HIDDEN=1024`, step 16); trainer `--hidden`; widening tool `n6_widen_nnue.py` | accumulator work scales ~linearly with H (NPS est. -35 %/-50 %, to be measured), VRAM/RAM modest, net 1.5x/2x size | warm start via widening possible; no C++ change |
| Deeper NNUE 16/32 (N7-G) | MISSING | engine has single output layer (H*2 -> 1 per bucket) | needs trainer + exporter + C++ inference + format version; feasibility/cost study first |
| Threat features (N7-H) | MISSING | no attack-based inputs | large (new feature set, incremental updates, new data pipeline); prototype/cost study only today |
| Checkpoint averaging | TOOLING PARTIAL | `--save-every-epoch` exists; averaging script missing | new runs must save epochs; average only epochs of ONE run |
| EMA | MISSING | not in trainer | small trainer patch (shadow weights) |
| LR schedules / WDL weight | PRESENT as flags (`--lr`, `--lr-final-ratio`, `--wdl-lambda`, warmup) | cosine/linear fixed; others small patch | cheap |
| Phase-balanced sampling, replay, hard-example, disagreement selection | MISSING (selector tools exist: `tools/n5_select_relabel.py`) | data mixing via `nnue_mix.py` | data work only, own data only, holdout exclusion |
| Quantisation optimisation | PARTIAL | QAT grids + fidelity gate (max 1.0 cp) | little headroom |

Measured basis: H512 20-epoch training on pack-auto-13-train-p4 = 2225 s (~37 min) on the RTX 4070; fixed-node 25k SPRT ~5 min at concurrency 5.

## 2. Resource constraints today
- Policy `tc_overlap=false`: no GPU training during exclusive cpu_tc stages (Gen13 calibration ~13:05-15:45, R0/R3 ~15:45-17:35). Calibration/release keep priority.
- Pilot overlap policy (GPU training parallel to <=8 CPU units) valid until 18:40; needs renewal for the evening.
- Night profile from 22:20 (no GPU training).
- Gen14 c0 (control) training ~20:00-20:40 stays fixed.

## 3. Candidate table (filled as results arrive)
| ID | Status | Commit | Net sha | Arch | Data | Seed | Train time | Val loss | NPS | Fixed-node Elo [CI] | TC Elo [CI] | Size | Decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| N7-A | screened (1 seed) | claude/n7-mirror | 1a3084dd… | BT-A3 H512 | pack-auto-13-train-p4 | 6 | 2225 s | 0.002995 (c0 0.002970) | open | +31.3 [+9.5,+53.3] vs Gen13 c0, 195 pairs, 25k nodes | open | = c0 | needs seed 2 + TC + NPS |
