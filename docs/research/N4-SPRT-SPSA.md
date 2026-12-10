# N4 experiments (exclusive CPU, immutable inputs)

## Native runner qualification
Use existing fastchess_plan.py prepare with --runner FASTCHESS --candidate CAND --baseline BASE --net N4 --openings OWN_UCI_LINES --out FRESH_DIR --teacher BASE --teacher-net N4 --teacher-nodes 20000 --pairs 200 --seed 4242 --concurrency 7 --tc 8+0.08 --elo0 0 --elo1 10 --exclusive-resources. Repeat at 10+0.1 with separate output. Run run-pilot PLAN --exclusive-resources then audit PLAN. This existing pilot produces own-teacher band 70..130 cp openings and verifies paired prefixes and actual rule draws; it is not a qualification of every fastchess version. No score adjudication in the acceptance run (existing draw contract); do not add arbitrary CLI claim_draw flags. If native runner adjudicates prospective claims, crashes, or exits early, reject it and use audited Python runner with claim_draw=False. No SyzygyPath. Compare both engines with identical Hash, Threads=1, no book, same net. Fixed-node tactical tests first. No SPRT results from the planner.

## Staged SPSA
Actual base N4 has 16 numeric search knobs, only eight core knobs independent of optional features; 8 more are conditional. Booleans are not continuous knobs. History gravity and time-management C++ constants must first be exposed and validated in isolated PRs before tuning; do not fabricate 50–70 UCI names.
```
python tools/n4_spsa_step.py plan --config configs/n4-spsa.json --binary N4_FAST --net N4.bnn --runner tools/sprt.py --openings DISTINCT_OWN_OPENINGS.txt --out work/spsa/core-000 --group core --exclusive-resources
python tools/n4_spsa_step.py run work/spsa/core-000 --exclusive-resources
python tools/n4_spsa_step.py update work/spsa/core-000
```
Continue with --previous work/spsa/core-000/next.json and new output directory. Config requires 3200 distinct opening lines for 200x16 pairs; shorten only before campaign start and retain independent holdout. Enable group pruning only with confirmed flags e.g. --fixed Futility=1; do not silently tune inactive parameters. Freeze fixed options across iterations. Forfeits and incomplete pairs block an update. Preserve all raw data. This is a staged 6400-game tuning campaign, not an overnight guaranteed win. c_end is end perturbation radius (integer min one); r_end is end learning-rate factor, a_end=r_end*c_end^2, standard power schedules .101 and .602. Start values are engineering priors, not optimal measured values. Final combined settings must beat the untuned reference on untouched paired games and LTC.
