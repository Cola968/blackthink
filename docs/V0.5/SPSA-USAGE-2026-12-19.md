# SPSA tuner usage (2026-12-19)

Tool: `tools/n6_spsa.py`, tests: `tests/test_spsa.py`.

**Rule: an SPSA result is only a CANDIDATE.** It must be confirmed by a separate fixed-sample SPRT (tools/sprt.py, candidate vs current defaults, own openings/seed) before any adoption. The tuner's own mini-matches are never evidence of strength.

## Method
Gains a_k=a/(A+k+1)^0.602, c_k=c/(k+1)^0.101 (A default 10% of iterations). Each iteration draws delta in {-1,+1}^n from `random.Random(f"{seed}:{k}")`, plays theta+ vs theta- (integer, clamped to [min,max]) as a paired-opening match via `tools/sprt.py --no-sprt-stop` with fixed `--pairs`, g=2*(score+ - 0.5), theta += a_k*g*delta/c_k. Output candidate = rounded mean of theta over the last 25% of iterations.

Parameter table (`PARAMS` in the script): name = UCI option, default, min, max, c, a. Groups: rfp, fut, nmp, lmr, see, razor, asp, prune, or a comma list of names.

## Files in `--out`
`spsa_state.json` (seed, A, k, theta, full history; atomically rewritten after every iteration), `spsa_log.csv`, `it<k>.jsonl/.pgn/.log` (match files), `result.json`.
Resume = rerun the same command; it continues at the stored k. An iteration killed mid-match is repeated with the identical perturbation (its partial state is deleted). Seed and A are taken from the existing state.

## Commands
Dry run (no games, synthetic noisy quadratic):
`python tools/n6_spsa.py rfp,lmr --out DIR --iters 300 --seed 1 --dry-run`
Real run (only when the machine is free):
`python tools/n6_spsa.py lmr --out DIR --iters 300 --pairs 16 --concurrency 2 --engine PATH/engine.exe --opt EvalFile=NET.bnn --opt Hash=64 --nodes 25000 [--time-budget SECONDS] [--stop-file FILE]`
Stop cleanly: create `DIR/STOP` (or the --stop-file) or use --time-budget; rerun to continue.
Tests: `python -m unittest tests.test_spsa` (about 2 s, no games).

## Limitations
Small pair counts give very noisy gradients (needs hundreds of iterations); one global score signal per iteration; parameters interact; fixed-node tuning may not transfer to time controls; the real-match path (sprt.py invocation, W/D/L parsing) has not been run in this session.
