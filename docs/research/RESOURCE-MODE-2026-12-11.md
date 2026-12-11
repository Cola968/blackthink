# Local resource mode — 2026-12-11

This note records reversible host-side changes made during Blackthink diagnosis. It contains aggregate measurements only; no credentials, game IDs, PGNs, or training data.

## Before

The owner reported 92% CPU, 100% GPU, and 94% activity on SSD C:. The active Windows plan was Balanced. `powercfg` showed maximum processor state at 100% on both AC and DC. The RTX 4070 power limit was 200 W (100% of its 200 W default; driver range 100–200 W). Eight CPU-heavy Python processes and the active Lichess engines already had `BelowNormal` priority. Claude's shared `work/RESOURCE-POLICY.md` records 4 Lichess slots (one reserved for a human), at most 6 rescore workers, no overlapping GPU training, C: free space 61 GB, and D: free space 528 GB; those free-space values were read from that policy, not independently remeasured here.

## Changes and observed state

- Set the active plan's AC maximum processor state to 75%; DC remains 100%. The Balanced plan was not replaced.
- Limited the eight Python processes that shared the same executable and 07:27:41 start time to logical processors 0–5 (`ProcessorAffinity=0x3F`). No process was stopped, and their priority remains `BelowNormal`. This limits effective CPU concurrency to six cores; it does not change the job's configured worker count. The Lichess processes and Claude process were not affinity-limited.
- Did not change the GPU power limit. `nvidia-smi -pl 150` was refused with `Insufficient Permissions`; the shared resource policy explicitly says not to bypass that restriction.
- Started no engine match, benchmark, or training job. The only test run was a four-case Python unit test for the new PGN/log summarizer (under 0.1 s, process-local `BelowNormal`, six-CPU affinity); no C++ suite ran. No PGN, checkpoint, or dataset was moved while jobs were active.
- After the CPU setting and worker affinity, total CPU samples were 60.9%, 65.9%, 66.1%, then 61.8%, 59.4%, and 60.0%. The samples are point-in-time host measurements, not a controlled before/after experiment.
- GPU activity varied with the existing training job: it measured 7% / 8.4 W / 47.5 °C in one sample and later 85% / 119.5 W / 76.7 °C, still under the unchanged 200 W limit. No GPU work was started or stopped by this session.
- C: disk activity later measured 0.6–3.3%; D: measured 0%. C: throughput was about 2.4–4.8 MB/s during those samples. This does not establish a causal drop from the owner's initial 94% report.
- No acoustic sensor was available, so fan noise in dBA and a sound reduction could not be verified. No fan controls or thermal protections were changed. `powercfg` confirms the 75% AC setting; the CPU utilization samples fell, but a separate frequency/power measurement did not establish the size of the processor-frequency cap.
- At a later verification on 2026-12-11, the active plan had returned to 100% AC and 100% DC. The cause was not identifiable from available evidence. The 75% AC value was reapplied with administrator permission and immediately verified (`0x4b` AC, `0x64` DC). That verification did not provide a post-reapply CPU utilization or acoustic measurement; do not treat the earlier utilization samples as measurements of this latest setting.

## Restore

Restore the AC processor-state setting with:

```powershell
powercfg /setacvalueindex SCHEME_CURRENT SUB_PROCESSOR PROCTHROTTLEMAX 100
powercfg /setactive SCHEME_CURRENT
```

The eight affinity changes are process-local and disappear when those processes exit. To restore only surviving processes from the identified group, first check executable path and start time, then set their affinity to `0xFFFF` (all 16 logical processors). The affected PIDs at application time were 2628, 8052, 8584, 14036, 14376, 14916, 15596, and 17172; do not apply this to a reused PID.

The NVIDIA limit remains at its original 200 W, so no GPU restoration is needed. The settings apply only to this PC and are not persisted by the repository.
