# E080 — aborted retry, no candidate evidence
2026-12-25 UTC. The existing authorized GitHub Codespace expert space waffle (2-core, 8GB) was observed stopped and hard $0.00/$0.00 spent, Usage blocked before resume. Prior included free quota unchanged.

At 20:08:40 the expected temporary path was no longer present after Codespace restart:
```
bash: cd: /tmp/cs-ag04-ft-20261225: No such file or directory
diff: test_futility_check.original: No such file or directory
START_E080 20:08:40
JOB_PID=2148
```
Host name command was in the failed preparation chain, so fresh hostname was not measured; same provider Codespace identity confirmed. A semicolon after the failed chain inadvertently proceeded to a partial baseline configure/build in the existing repository working directory. No test-only preinclude was applied, no pinned source or candidate was used in that partial attempt, and no scientific result was collected. The exact process group of PID2148 was observed as PGID2146 and sent TERM. The process ceased, with no remaining PID2146/2148 at 20:09:20. Git initially exhibited only the accidental untracked REF/ directory and TEST-ONLY-PORTABILITY.patch, plus ignored job logs. All five newly created files/directories were verified untracked by git ls-files and moved (not deleted) to isolated ephemeral /tmp/ag04-e080-aborted-own-files. Git status --short returned empty and the existing branch was unchanged, no source changes or commits. The provider UI independently showed No changes.

Provider STOP confirmed around 20:09:40, deadline 20:14 met; GitHub displayed “Codespace ‘expert space waffle’ stopped.” and inactive listing. After stop: $0 billable, $0.41 gross entirely discounted; hard $0.00/$0.00 Usage blocked after reload. No retry. No raw-data/model transfer, no public upload, no PC use.

Future run setup must assume /tmp is not durable across Codespace stop/resume; reconstruct exact source/artifacts under a new isolated directory in a strict fail-fast bash command (set -euo pipefail and no unconditional separators after failed preparation), verify all pinned source/network/patch SHAs before compiling. The previous known CMake baseline test-only portability issue remains unvalidated. No NPS or strength claim.
