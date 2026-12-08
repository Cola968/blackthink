# N3 overnight pipeline: how to resume after a VM restart

The cloud VM kills all processes when the session idles (seen repeatedly on 2026-12-08); disk persists. Everything is restart-safe.

1. Start exactly one process: `setsid nohup /home/user/nnue-data/overnight_n3.sh >/dev/null 2>&1 &`
   (it waits for the generator, restarts `chainN3.sh` itself if it is dead, and skips steps with a marker in `/home/user/nnue-data/n3/overnight.state/`).
   Check for duplicates first: `pgrep -af "overnight_n3|chainN3"`.
2. Generator resume: existing games (`/home/user/nnue-data/n3/data/N3/games/*.json`) are never deleted; on restart they are re-validated (python-chess replay)
   before new games are played. This took > 20 min single-threaded for ~104k games and was killed by the VM each time; the validation is now spread
   over the 4 workers (`tools/resume_parallel_validation.patch`, applied to the frozen tree `/home/user/bt-n3gen`; `nnue_datagen_native.py` is not part of the config hash,
   `nnue_data.py` is and is untouched).
3. Progress: `tail -n 3 /home/user/nnue-data/n3/overnight.log; tail -n 1 /home/user/nnue-data/n3/gen_N3.log`. Failure cause: `cat /home/user/nnue-data/n3/overnight.state/FAILED`.
4. Result: `/home/user/bt-n3/N3_MORNING_REPORT.md` and branch `n3-overnight-results`.
5. GPU kit (step added after the mix): `/home/user/nnue-data/n3/gpukit/` and branch `claude/n3-data-final` (hash manifest, parts < 100 MB, join with `tools/n3_pack_split.py join`).
