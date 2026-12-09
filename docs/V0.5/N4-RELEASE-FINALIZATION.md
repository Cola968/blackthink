# N4 release finalization: local evidence runner, not production release

This branch is based on `codex/n4-fast-export`. It adds
`tools/n4_release_gate.py`. Its three independent stages are bound to input
SHA-256 hashes, emit atomic JSON reports, and use an exclusive OS lock that is
released when the process dies. It requires Python 3.11+ and the existing
Blackthink dependencies. It does not own the active generator, GPU supervisor,
Lichess bot or deployment. It never writes to the original snapshot.

## Execution order on the owner PC

1. Allow the existing 150,480-game snapshot pack/QC and authorized early GPU
   training supervisor to finish. Do not start a second trainer or a second
   export of the same snapshot while the old exporter is working.
2. Obtain the files from this branch in a separate worktree. If Git credentials
   are unavailable, retrieve the individual files via the existing GitHub
   integration with blob SHA verification. Reuse the already locally built
   baseline and V5 binaries only if their full build manifests and hashes match.
3. At a resource boundary, run the full export gate with the existing immutable
   snapshot and its completed baseline dataset. It imports the exact filtering,
   split and shard settings from the baseline manifest instead of guessing.
   It recreates the candidate export once, compares every manifest field except
   the exporter hash, verifies both datasets using the repository verifier, and
   checks every source game hash. On restart a completed candidate dataset is
   reused and revalidated.
4. Only when the production CPU, pack/QC and matches are not competing for the
   cores, run the 8/12/16-worker comparison with baseline and V5 in alternating
   order. The `--exclusive-cpu` flag confirms that the operator actually arranged
   an isolated window; the tool cannot prove exclusive CPU access. It compares
   deterministic non-timing records across all worker counts and executables.
5. For the V11 fast-kernel backport from `codex/v20-strength-kernels`, verify
   the actual local V11 source hashes, build both source trees with identical
   settings, and repeat search/perft/NNUE parity. Then run the time strength
   gate using the same N3 net for both binaries. H1 must be accepted at both
   3+0.03 and 10+0.1, with disjoint opening positions. Use the existing
   independent opening files. An inconclusive result does not promote.
   Existing N4 network acceptance remains the milestone supervisor's job,
   not this equal-network V11/V20 speed test.
6. Only after full parity and QC, measure integrated unique QC-passing
   positions/hour on a new non-overlapping trial domain, not the repeated
   opening timing fixture. Use a fresh campaign ID/root and source hashes for
   any eventual producer switch; never append V5 data to the old manifest.
   Existing raw data, validated snapshots and milestones remain intact.
   A V11 kernel update requires separate strength acceptance and no active
   Lichess game at switch time; a single bot instance is mandatory.

## Commands (PowerShell; variables are the verified local paths)

```powershell
# The owner-local Codex session resolves paths from the existing campaign and
# build manifests, not from guessed file names.
& $python $gate export --baseline-dataset $finishedSnapshotDataset `
  --source $immutableSnapshot --exporter $fastExportScript `
  --expected-games 150480 --exclude-openings $frozenOpeningExclusions `
  --workers 2 --out $exportEvidence

# Run only AFTER arranging exclusive CPU access; this is a timing fixture.
& $python $gate workers --baseline $oldNative --candidate $v5Native `
  --net $verifiedN3 --openings $indexed64Openings `
  --benchmark-script $workerBenchmarkScript --out $workerEvidence `
  --exclusive-cpu

# V11 baseline and backport, NOT the self-play native executable.
& $python $gate strength --baseline $v11Binary --candidate $v11FastBinary `
  --net $verifiedN3 --openings $screenOpenings `
  --confirm-openings $independentConfirmOpenings --sprt-script $sprt `
  --out $strengthEvidence --exclusive-cpu
```

If the baseline used no opening exclusion file, omit that specific argument.
The full export identity must match all game hashes. Reports named result.json
are PASS only after validation; a stale partial report is not acceptance.
Worker gate PASS means native timing improvement only, not integrated speed.
All commands run without repeated AI calls. A process killed during a match
reuses the bound pair-state records on the next invocation.

## Actual verification of this runner

- Five unit tests passed (manifest parity, rejection of filter/source/split
  differences, identity binding, OS-lock exclusivity, atomic report replacement).
- End-to-end export gate passed on 128 real Blackthink N3 game files: 2,800
  rows, identical byte-level hashes for every shard, filter counters and source
  game identities; both dataset verifications passed.
- Restart reuses the candidate, then verifies it and the baseline again.
- The worker and strength stages are implemented but not yet tested on the
  owner PC. No 150,480-game parity, Ryzen speed or additional Elo is claimed.
- The 25M/2h target remains unproven. At 1.18M unique exported positions/hour,
  25M takes approximately 21.2 hours before subsequent stages; 12.5M/hour is
  required to generate 25M in 2 hours.
