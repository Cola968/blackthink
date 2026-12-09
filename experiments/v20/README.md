# V20 — N3 strength experiments and exact fast kernels

Based on experimental V19search (all previous flags default off). Not a patch for production main or a claim about the existing Lichess binary. Same own N3 network, SHA-256 ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e.

## Search patch
- SEEOrder: demotes SEE-negative, nonpromotion captures below quiets in main search, except the preferred TT/PV move. No capture is excluded. Qsearch remains unchanged. This modifies ordering and therefore can change selective search results.
- RecaptureExt: a single additional ply for a profitable recapture onto the previous capture square, at depth 1 in an open-window PV outside check; absolute ply <12. No extensions in explicit mate mode. Previous null move cannot masquerade as a capture.
- UnstableTM: on completed iteration with a new root best move or score drop >60cp, use up to 85% of soft allocation before beginning another iteration rather than the baseline 50%. Hard limit unchanged. Fixed-node and fixed-movetime paths unchanged. All flags default off.

## Fast-kernel patch (separate)
Port already tested V5 generator move geometry, fast stalemate proof, virtual-occupancy legality, directional SEE and integer NNUE kernels into the V20 tournament search. No search policy changed. Restores A2-compatible evaluation format alongside original A1. N3 fixed-depth results verified bit exact. All timing results depend on CPU, compiler and actual game controls. No training labels changed.

## Reproduce
From experiment root as described in V19:
```bash
cp -r v19search v20search
(cd v20search && git apply ../patches/v20-search.patch)
bash build_v14.sh v20search
cp -r v20search v20fast
(cd v20fast && git apply ../patches/v20-fast-kernels.patch)
bash build_v14.sh v20fast
for b in v20search v20fast; do
  g++ -O3 -march=x86-64-v3 -std=c++20 -pthread -I "$b/src" test_v20_safety.cpp "$b"/src/{eval,evaluator,nnue,sha256,position,movegen,search,see,tt}.cpp -o "$b/test_v20_safety"
  "$b/test_v20_safety" n3-best-verified.bnn
  "$b/test_see"
done
python benchmark_v20.py 8 6
python benchmark_v20.py 9 8
export BT_NET=/absolute/path/to/n3-best-verified.bnn
export BT_NET_SHA256=ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e
V18_BINARY=v20search/blackthink V18_EXTRA='{"seeorder":{"SEEOrder":1},"recap":{"RecaptureExt":1}}' python match_v18.py n3-v20-nodes nodes 8000 850 20 seeorder recap
V18_BINARY=v20search/blackthink V18_EXTRA='{"seeorder":{"SEEOrder":1},"unstable":{"UnstableTM":1},"fast":{}}' V18_PATHS='{"fast":"v20fast/blackthink"}' python match_v18.py n3-v20-clock clock 3000 900 24 seeorder unstable fast
```
Run timing campaigns only on uncontended CPUs, separate from training and NPS benchmarks. Use a new opening set for independent confirmation, and longer time controls. No promotion without confirmation. No changes to main, N4 production, or live Lichess.
