# Overlap study phase A – evaluation and SEPARATE 15 % proposal (2026-12-19, 18:30)

**Status: proposal. `leases/policy.json` is unchanged (deny: no overlap of gpu_train with selfplay / cpu_fixed). Benchmark 2 stays documented as NOT PASSED under its pre-registered criteria (fixed-node 9.1 % [6.2, 12.6] vs <5 %).** Nothing here reinterprets that result.

## 1. Measured (phase A, 120 s steady-state windows after start-up, real production selfplay: native supervisor, nodes 2500, teacher A11W; training = production command, pack-auto-11-train)
Each scenario is ONE 120 s window (no repetitions) → the numbers have no confidence interval; they are point estimates. Start-up (6–10 s to the first committed block) is measured separately and excluded.
| scenario | games/h | positions/h | train steps/s | GPU W / max °C | SM clock (min) |
|---|---|---|---|---|---|
| training alone | – | – | 30.85 | 116 / 73.6 | 2814 (2805) |
| selfplay 8 alone | 153,986 | 9.97 M | – | – | – |
| selfplay 12 alone | 200,539 | 13.02 M | – | – | – |
| selfplay 16 alone | 213,060 | 13.73 M | – | – | – |
| 6 workers + training | 121,062 | 7.86 M | 29.26 | 113 / 73.0 | 2812 (2805) |
| 7 workers + training | 134,222 | 8.69 M | 29.00 | 119 / 77.4 | 2805 (2805) |
| 8 workers + training | 143,202 | 9.27 M | 28.52 | 118 / 77.3 | 2805 (2805) |
(Positions are raw committed positions of finished blocks; ~65 per game. The accepted share after QC is ~97.5 % (dup/holdout exclusion 2.4–2.7 % in gens 10–12), independent of load.)

Derived: selfplay worker scaling alone 8→12 workers +30.2 %, 8→16 +38.4 %; 12 workers = 94.1 % of 16. Overlap loss vs the same worker count alone (8 workers): games/h **−7.0 %**; training steps/s −5.2 % (6 w), −6.0 % (7 w), −7.6 % (8 w) vs training alone.
Overlap loss of selfplay vs the BEST alone setting (12 workers): 8 w+train = −28.6 % (the 4 cores the overlapped job does not use are not recovered).
Combined index (selfplay vs best alone 16 w + training vs alone; serial = 1.00): 6 w 1.52, 7 w 1.57, 8 w 1.60 (+60 %). Best parallel worker value of the tested ones: **8**. 12 workers + training was not measured.
**Reproducibility:** fixed-node mini-matches (25k nodes, 12 pairs = 24 games): idle×2 and load×2 produce identical sorted move lists (3/3 comparisons identical). Selfplay data identity under load (400 games, same seed): scheduled in the exclusive night-test block (pending).
**Thermal/clock:** SM clock never dropped below 2805 MHz in any 120 s window with training (no clock throttling visible); max 77.4 °C, ≤119 W. The throttle-reason mask was non-zero in all windows including idle (also at 210 MHz), so it is not interpretable as throttling. **120 s windows cannot show long-run thermal behaviour** (no 10-min run, phase B not executed).

## 2. Two things phase A makes certain, independent of any overlap decision
1. **Worker count for selfplay alone:** 12 workers deliver +30 % games/h versus the old 8 (16 workers only +6 % more). I set the day-mode selfplay to **12 workers** (scheduler writes `auto/config.json`; effective at selfplay-13; night profile keeps 4). Games are index-seeded, so the data content does not depend on the worker count. Expected selfplay-13 duration at 12 workers ≈ 200,000/200,539 h ≈ 60 min instead of ≈ 84 min.
2. **Phase B is not needed:** no phase-A result shows a large optimisation potential that affinity or fewer torch threads could realistically close; the structural limit is the generation dependency below. Not executed.

## 3. Generation dependencies: where overlap can and cannot pay (measured stage times: selfplay 60–84 min, qc+mkpack 12, train 34 min/candidate (20 ep), export 2 + fixed-node SPRT 2.5–15, STC 12 each)
- selfplay k+1 needs the champion of generation k; training k needs the data of selfplay k → **no cross-generation overlap is possible**; the critical path is selfplay → qc/mkpack → trainings → evals.
- Inside a generation the orchestrator runs candidates strictly one after another (train → export → fixed-node → STC → next train). Overlapping candidate i's fixed-node/export with training i+1 would therefore need a restructured orchestrator (infrastructure, not done, not proposed). **Hence an approved GPU+CPU-test overlap would currently help only independent jobs** (King Mirroring, H768/H1024 or other architecture trainings, Codex build/regression and fixed-node screens), not the generation chain itself.
- GPU idle share inside a generation: selfplay + qc/mkpack ≈ 72–96 min of ≈ 4.3 h (≈ 28–35 %), i.e. roughly one 35-min independent GPU training fits into every selfplay stage.

## 4. Proposal (15 % threshold; needs the owner's approval; day only)
Rule as the owner stated it: selfplay overlap loss ≤15 % **including the upper confidence bound**, a measurable total-time gain, and for fixed-node SPRT strict reproducibility/comparability. TC tests, external calibrations and release validations stay exclusive; the night never inherits a day approval.
| combination | measured loss | upper bound | repro / comparability | decision proposed |
|---|---|---|---|---|
| independent GPU training (KM/H768) with selfplay, ≤8 selfplay workers | selfplay −7.0 % vs 8 w alone (single window, no CI); training −7.6 % | none from phase A; engine-level NPS upper bound under GPU training 12.6 % (benchmark 2, 5 block pairs) | selfplay data seed-deterministic; identity check pending | **allow, with an automatic check**: the first overlapped selfplay logs games/h; revert to deny if loss vs the same worker count >15 % |
| independent fixed-node tests / builds (Codex, ≤8 cpu units) with gpu_train | nodes/s −9.1 % [6.2, 12.6] | 12.6 % < 15 % | 24/24 games identical idle vs load | **allow for fixed-node only (not TC)**, each user (Codex) still needs its own grant; results comparable because fixed-node outcomes do not depend on speed |
| anything time-controlled, external calibration, release validation | TC NPS −10.4 % [7.8, 12.4] | – | timing-dependent | **stay exclusive** |
| night 22:00-09:00 | – | – | – | **no day approval transferred**; the quiet-night profile (own rules, own listening/fan criteria) governs |
Cost for the generation chain: with a KM job overlapped, an 8-worker selfplay stage takes ≈ 70 min instead of 60 min (12 workers alone) – about +10 min per generation – in exchange for one extra independent experiment per generation (≈ 35 min GPU). The worker count during an approved overlap would be 8 (12 + train unmeasured).

## 5. 24 h extrapolation (forecast from measured stage times; not a measurement)
Per generation, 4 candidates, 12 workers: selfplay 60 + qc/mkpack 12 + training 4×34 = 136 + export/fixed-node ≈ 20–60 + STC (1–2 passing candidates) 12–24 ≈ **4.0–4.9 h** (central 4.3 h) serial; with the 8-worker selfplay of the old configuration it was ≈ 4.7 h.
Day window 09:00–22:00 (13 h) minus ≈ 1.7 h exclusive release block (T0/T2/T3) tomorrow: ≈ 2.6 generations/day-window; the night profile (4 selfplay workers ≈ 22 games/h-equivalent ≈ 77k games/h, no TC, GPU training only if the listening test passes) lets the next selfplay run overnight (≈ 2.6 h for 200k games) but trainings stay off until 09:00 unless the duty-cycled GPU mode is approved after the test. Realistic: **≈ 3 full generations per 24 h only if the night can train; ≈ 2 with the old quiet rule**; the proposed overlap adds ≈ 1 independent experiment per generation (KM etc.) at ≈ +10 min per generation, not additional generations.
