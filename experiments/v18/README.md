# V18 — tactics at the horizon, quiet reply ordering and restart-safe tests

Separate experiment from V17, no production deployment. N3 net is private and pinned:
ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e.
The two additions default OFF.

- CounterMove: port the V13 quiet reply table indexed by previous moving piece and target square. Used after killers, in main search only. Learn from quiet fail-high cutoffs, reset on ucinewgame. N2 exploratory results cannot be promoted on N3.
- QCheckCapture: retain legal SEE-negative capture if it gives check at qsearch. SEE deliberately ignores pinned attackers; a legal forcing capture can be underestimated. Temporary position make/unmake only; no evaluator or repetition changes. Existing tactical legality checks remain. Does not add quiet checking moves.
- Targeted regression from an independently verified legal constructed position:
  `3bk3/3p1p2/4r3/7Q/2B5/8/8/K3R3 b - - 0 1`
  Search restricted to e6e7 at depth 1: h5f7 is legal mate after the move, but SEE reports -680. Old horizon result classical cp -845 (not mate). The regression tests the altered search on classical and N3.
- V18 runner: one lock per tag, atomic/fsynced checkpoints after a complete swapped-color pair. Strict pinned network, engine, referee, opening and runner SHA-256, options, time control, CPU model and affinity. A watchdog fails on stalled pair, never adjudicates. Resume with BT_RESUME=1; replays only uncommitted pairs. A different manifest is rejected. Test on same uncontended hardware; a fingerprint cannot prove identical external CPU load.

## Reproduction
Use V17 experiment setup, build v17time, copy files from this folder to experiment root.
```bash
cp -r v17time v18search
(cd v18search && git apply ../patches/v18-search.patch)
bash build_v14.sh v18search
python test_resume_v18.py
python test_v18_horizon.py
export BT_NET=/absolute/path/to/n3-best-verified.bnn
export BT_NET_SHA256=ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e
V18_EXTRA='{"counter":{"CounterMove":1},"qcheck":{"QCheckCapture":1},"corr":{"CorrHist":1}}' python match_v18.py n3-screen nodes 12000 500 24 counter qcheck corr
python summarize_v18.py
```
For confirmation: new openings, same binary and same N3, one change, clock 10000 and BT_INCREMENT_MS=100. Fixed-node and timed results never pooled. No claims of absolute Elo or EAS.
