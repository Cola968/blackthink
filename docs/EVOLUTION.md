# Blackthink Evolution (experimental)

A local, bounded experiment controller for search and future NNUE candidates.
It does not modify the live engine, Git branches, or releases. It never makes
network requests, calls a language model, installs packages, or starts training
on its own. The operator supplies and reviews a local JSON plan. A plan may
contain trusted commands for code generation, building, training and testing.
These commands run with the operator's privileges, not in a security sandbox;
never execute automatically downloaded or unreviewed model-generated commands.

## Workflow

1. Keep a frozen, verified, self-contained Blackthink binary as the initial
   experimental reference. Plan at most eight hypotheses.
2. The optional LMR proposal generator copies only the source/build files and
   changes exactly one existing LMR divisor; it refuses unexpected source
   patterns, no-op edits and out-of-range parameters.
3. The controller generates/builds a candidate through explicit local commands,
   freezes its binary, runs correctness checks and sanitizer commands (both
   mandatory outside smoke mode), and retains every log.
4. It runs the existing paired-opening match runner on a short time control.
   Non-smoke runs require 100–2000 pairs and an equally configured one-thread
   match runner. A passing candidate also receives a fixed-size confirmation
   on disjoint opening move sequences and a longer time control.
5. Both matches must report the positive SPRT verdict, a positive lower 95%
   interval, completed paired counts and zero forfeits. A candidate which
   passes becomes the **experimental** reference for the next queued match.
   Failed or inconclusive candidates are retained as evidence without selection.
   Fixed-size matches use the existing SPRT statistic at the final sample,
   not sequential early stopping.
6. A separate independent acceptance with fresh openings, adequate sample size,
   platform/regression tests and review is still needed for any release. Opening
   sequences may transpose to the same position. Repeated testing can also
   overfit the suites; this controller is not proof against every regression.

The controller copies the binary, selected openings and current match runner
into a new result directory, hashes them and checks integrity. It writes
`events.jsonl` for live monitoring, final `results.json`, `champion.json`,
individual logs and PGNs. The latter champion marker always has
`release_approved: false`. It does not resume a partially completed run; start
a new result directory and preserve the logs. An error is recorded and yields
a nonzero exit code; later candidates can still be checked unless the champion
was corrupted.

## Quick start

Use an independently reviewed candidate checkout and build. Run on an idle
machine, not concurrently with rating tests or another GPU training job.

```sh
python -m unittest discover -s tests -p test_evolution.py
python tools/evolution_propose_lmr.py --source . --out /tmp/bt-lmr-235 --divisor 2.35
python tools/evolution.py /path/to/plan.json --out /path/to/new-result-directory
```

The last command is validation only. Add `--execute` to explicitly execute
the trusted plan. Add `--smoke` for a 1–4-pair-per-phase integration test that
can **never** select a candidate. Python-chess is required for live matches,
as for the existing SPRT runner. No additional Python dependencies are needed
for the controller or proposal generator.

Example plan for Linux (replace all paths with real local paths, adjust
toolchains, and provide independently prepared, unique opening sets). On
Windows use actual executable and CMake configuration paths; Windows acceptance
is pending. All command arguments are passed without a shell. Paths in
`baseline`, `binary` and `openings` are relative to the plan file unless
absolute. Commands run inside the fresh candidate result directory. The
placeholders `{python}`, `{candidate_dir}`, `{candidate}`, `{champion}` are
expanded literally; `{candidate}` points to the build output during
preparation and to the frozen copy during checks.

```json
{
  "baseline": "/absolute/path/to/approved/blackthink",
  "options": ["Hash=16"],
  "screen": {"pairs": 100, "tc": "3+0.03", "openings": "/absolute/path/to/screen.txt"},
  "confirm": {"pairs": 100, "tc": "10+0.1", "openings": "/absolute/path/to/holdout.txt"},
  "candidates": [
    {
      "id": "lmr-235",
      "kind": "search",
      "hypothesis": "Changing the LMR divisor from 2.25 to 2.35 improves strength",
      "provenance": "Record exact source SHA, compiler/version/flags and local OS",
      "prepare": [
        ["{python}", "/absolute/path/to/blackthink/tools/evolution_propose_lmr.py", "--source", "/absolute/path/to/approved/source", "--out", "{candidate_dir}/source", "--divisor", "2.35"],
        ["cmake", "-S", "{candidate_dir}/source", "-B", "{candidate_dir}/build", "-DCMAKE_BUILD_TYPE=Release"],
        ["cmake", "--build", "{candidate_dir}/build", "-j", "2"],
        ["{python}", "-c", "import shutil,sys; shutil.copy2(sys.argv[1],sys.argv[2])", "{candidate_dir}/build/blackthink", "{candidate}"]
      ],
      "tests": [
        ["ctest", "--test-dir", "{candidate_dir}/build", "--output-on-failure"]
      ],
      "sanitizers": [
        ["cmake", "-S", "{candidate_dir}/source", "-B", "{candidate_dir}/asan", "-DCMAKE_BUILD_TYPE=Debug", "-DCMAKE_CXX_FLAGS=-fsanitize=address,undefined -fno-omit-frame-pointer"],
        ["cmake", "--build", "{candidate_dir}/asan", "-j", "2"],
        ["ctest", "--test-dir", "{candidate_dir}/asan", "--output-on-failure"]
      ]
    }
  ]
}
```

Use separate ThreadSanitizer checks where available. The runner verifies
command exit status, not that the operator's supplied checks are actually
comprehensive. A different prebuilt binary may instead be supplied through
`"binary": "/absolute/path/to/candidate"` instead of `prepare`.

## NNUE and future recursive improvement

The shared `kind: "nnue"` candidate interface is ready for a future local
trainer: a reviewed preparation sequence will generate/validate positions,
train a network, export/quantize it and build a **self-contained** UCI
candidate with embedded weights. Record the dataset/license, trainer version,
seed, architecture, checkpoint hash and config as provenance. Do not use a
binary that silently reads mutable external weights. Validate scalar/SIMD
agreement and accumulator updates before the match. The Studio trainer
JSONL schema can be emitted by the future trainer; the controller emits its
own experiment events.

No NNUE trainer, automatic datagen, LLM code-proposal API, SPSA optimizer, or
unattended recursive retraining is included in this version. The bounded LMR
generator and candidate selection are implemented today, with the queue
comparing against the latest selected experimental binary (not automatically
rewriting its source). A later iteration can use an independently approved
winning source checkpoint as its source for a new experiment. Do not attach
this system to a rated human game.
