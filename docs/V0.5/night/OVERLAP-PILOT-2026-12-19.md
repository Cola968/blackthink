# 24 h overlap pilot (owner approval 2026-12-19 ~18:35) – changes, controls, revert, concept

## Approved scope (day only)
- independent GPU experiments (King Mirroring, H768) in parallel with <= 8 selfplay workers; GPU training in parallel with Codex builds / fixed-node tests (<= 8 CPU units); **never** selfplay + Codex tests + GPU training together.
- Exclusive as before: time-control tests, external calibration, champion validation under TC, release tests. Night profile does not inherit anything. Regular day selfplay stays at 12 workers (an overlapped selfplay stage needs <= 8 workers; the 12-worker stage conflicts with a GPU job by design).
- Validity: until 2026-12-20 18:40 and only inside 09:00-21:40 local time (enforced in `n6_leases._policy`; outside, every overlap switch is forced to deny, also after 18:40 tomorrow).

## Changes (all reversible)
| change | file | revert |
|---|---|---|
| pilot policy | `gen2-run/leases/policy.json` (pilot block); previous deny policy saved as `leases/policy.pre-pilot.json` | copy `policy.pre-pilot.json` over `policy.json` (the guard does this automatically on rollback) |
| lease module: pilot validity/day window, 3-way rule | `bt-res`/`bt-nr` `tools/n6_leases.py` (commit see git log) | `git revert` of that commit; policy without `pilot` block behaves exactly as before |
| guard (monitoring, rollback, delay accounting) | `tools/n6_overlap_guard.py`, daemon, log `gen2-run/overlap-pilot/` | stop the daemon (lock `overlap-pilot/guard.lock`); nothing else depends on it |
| first long-overlap check | `tools/n6_pilot_check.py` (one-shot) | – |
| tests | `tests/test_overlap_pilot.py` (6 tests: validity, day window, <=8 units, 3-way, TC exclusive, fallback file) | – |
Orchestrator restarted at a stage boundary (child None) only to load the new lease module; no stage was interrupted.

## Controls
1. **Automatic rollback** (guard, every 30 s): during a real overlap (gpu_train + selfplay/cpu_fixed lease) after a 3 min ramp it compares 5-min windows: selfplay games/h against workers x 19,248 games/h (= the measured 8-workers-alone rate per worker) and training steps/s against the alone reference (30.85 steps/s production command; per-job references in `overlap-pilot/train_ref.json`). Loss >15 % in two consecutive windows, GPU temp >82 C, SM clock <1500 MHz while busy, free RAM <2.5 GB (3 samples) or non-finite / spiking training loss -> `policy.json` := `policy.pre-pilot.json`, `overlap-pilot/rollback.json` written. It never kills anything; running leases finish.
2. **Delay accounting**: for every selfplay overlap the guard logs window length, games produced, the time the same games would have taken at the regular 12 workers alone (200,539 games/h), the resulting delay and the net time saved (= GPU-job time that ran inside the window); fixed-node overlaps log duration with the measured <= 9.1 % [6.2, 12.6] node-rate loss as the bound. File `overlap-pilot/pilot-log.jsonl`.
3. **First long overlap**: `n6_pilot_check.py` (queued; runs under the real pilot policy): training alone vs training + 8-worker selfplay for ~10 min; GPU temp trend (first vs last minute), power, SM clock, free RAM, loss stability. Result `overlap-pilot/pilot-check.json`.
4. **Selfplay data under load**: same seed 12, same game indices, same config (2 workers, 200 games) idle vs while training: order-normalised checksums (sorted game rows, sorted multiset of 32-byte position records) and per-file hashes (also in the exclusive night-test identity check: 400 games, 4 workers, idle x2 vs full load).
5. **Training quality**: first N steps of the overlapped run vs the alone run (same seed/pack/args): train-loss per logged step (identical / max abs and relative difference) and validation loss at the epoch end.
6. **Codex**: informed in `docs/V0.5/CPU-LEASE-CODEX-DECISION-2026-12-19.json` (branch claude/n51-night): usable only through a lease (`cpu_fixed`, units <= 8, 40 min for builds), refused at night and whenever cpu_tc / the 3-way combination would arise.
8. **24 h balance** (due 2026-12-20 ~18:40): completed generations, additional GPU experiments, Codex test throughput, measured time savings, temperatures, rollbacks – from `pilot-log.jsonl`, `hw.csv`, `guard.log`, `auto.log`, lease logs.

## Concept (not implemented): which independent candidate trainings could be pulled forward inside a generation
Per generation the four candidates c0/v1/v2/v3 share one data pack and one start checkpoint (the champion at generation start), differ only in hyper-parameters (and v2's pool), and each candidate is compared against the champion **at the time its SPRT runs**. Findings from the code and the c0 case:
- **Trainings are mutually independent** (same pack, same seed 6, no candidate reads another's output); only the *evaluation baseline* depends on earlier decisions (if c0 is promoted, v1-v3 are tested against c0, not against A11W – this changed tonight).
- Pulling trainings forward (train v1/v2/v3 while c0 is evaluated) is possible **without changing the comparison logic** if (a) the baseline of each candidate is still resolved at its evaluation time (never at training time), (b) data/pack and seeds stay identical (training is seed-deterministic; the pilot check measures how far overlap changes the numbers), (c) fixed-node results do not depend on speed (24/24 identical games under load), and (d) STC/long-confirm stay exclusive.
- Constraint: gpu_train is a singleton, so trainings cannot be parallel with each other; the gain is only to start training i+1 while i's export/fixed-node run (cpu_fixed <= 8 units, allowed by the pilot) – worth 12-45 min per generation – and to run independent architecture trainings (KM, H768) in the selfplay stage.
- Risks to rule out before any implementation: the three-way rule (training + selfplay + fixed-node), a candidate trained but rejected wastes only GPU time (no data effect), the "promote earlier candidate -> baseline changes" case must stay as is, and the state machine (`do_cand` is strictly sequential) would need a second queue for pre-trained candidates. A minimal design: a `pretrain` list in the generation state that the orchestrator consumes in the same order; evaluation unchanged. Requires an orchestrator change -> not now.
