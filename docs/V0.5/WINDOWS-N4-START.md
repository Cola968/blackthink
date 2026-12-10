# Windows N4a launch preflight (owner's W39-GamingPC)

The reported blackthink.exe dialog names libunwind.dll. The existing CMake
configuration only set the compiler bin directory in CTest PATH; launches from
Python/Explorer were not covered. The new Windows post-build step stages the
recursive PE import closure from the selected compiler's directories, including
transitive libunwind.dll if imported. It never downloads DLLs, changes system
PATH or touches a running campaign. A conflicting runtime fails closed.

**No Windows or RTX 4070 run has been verified by the remote author.** Do not
report the problem resolved until the owner-local UCI and CUDA smoke tests pass.

1. Sync this branch into an isolated worktree. Check actual process state:
   never start a second trainer or modify an active campaign executable. Reserve
   GPU exclusively against the existing supervisor, including its future launch.
   If a main training run is active, preserve it. CPU generation may continue.
2. Build clean in a separate build directory, using the existing working
   compiler and original release options. CMake stages DLLs automatically for
   GNU/Clang Windows targets. Read CMAKE_CXX_COMPILER from that build's cache.
   For an already-built isolated binary use PowerShell (actual paths required):

       python tools/windows_runtime.py --exe $engine --compiler $compiler --smoke --net $n3Net
       python tools/windows_runtime.py --exe $engine --compiler $compiler --verify-only
       python -c "import torch; assert torch.cuda.is_available(); x=torch.ones(1024,device='cuda'); assert x.sum().item()==1024; torch.cuda.synchronize(); print(torch.cuda.get_device_name(0))"

   The UCI smoke uses an environment without the compiler on PATH. Resolve
   missing runtime from the same compiler installation; an optional explicit
   --runtime-dir can point to its trusted target runtime directory. Do not fetch
   random DLLs or bypass PowerShell policy. Also validate the isolated V11
   reference binary if needed, not the live bot executable.

3. Existing pilot arms are BT-A2 H256 + king buckets + material scheme 1;
   scratch (no H128 init), SCReLU, pairwise, factorized and WDL10/25 variants.
   Use actual labelled WDL coverage and verified pilot evidence, not assumed
   WDL or a presumed architecture winner. With no passing variant, use
   A2-mat-h256-scratch as the score-only reference. The runner omits WDL arms
   when labels are unknown. Do not fabricate outcomes.

       python tools/n4_boost_plan.py --stage pilot --epochs 12 --pack $pilotPack --quality-report $pilotQC --engine $engine --v11-engine $v11 --n3-net $n3Net --n3-checkpoint $n3Checkpoint --screen-openings $screen --confirm-openings $confirm --out $out
       python tools/n4_boost_execute.py --plan "$out/pilot-5m/pilot/plan.json" --arm A2-mat-h256-scratch --phase train --exclusive-gpu

   The plan verifies the pack and bound quality/sanity evidence; use only the
   existing verified dataset. Keep the 25M pack and its supervisor intact;
   don't create a duplicate 5M run if the requested candidate already exists.
   GPU-only authorization permits only train/pack verification/export, never
   NPS or matches; the local operator must guarantee that no automated GPU
   start can overlap. The plan uses one Torch CPU thread (no multiprocess
   DataLoader). Measure throughput and CPU contention rather than asserting ETA.

4. Export includes the 1,000-row held-out pure NNUE comparison with the
   integer reference plus QAT/quantization metrics. Check
   n3-run-report.json -> export_report -> heldout_engine_audit (positions >=
   1000 and integer_mismatches == 0) and all binding Q3 gates. Do not rerun
   training if a validated checkpoint exists and only export failed: rerun
   exporter on the same saved best.pt after DLL repair, then validate artifacts.
   Do not promote a candidate before independent fixed-node and real-time SPRT
   tests with clean resource window; runner uses claim_draw=False. No teacher
   swap before strength acceptance. Rapid 6-epoch warm starts require compatible
   accepted architecture; this initial H256 run is scratch.

No polling, no changes to main, no automatic timed match during generation.
