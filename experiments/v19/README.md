# V19: search selectivity, TT ordering, precomputed leaper targets

Experimental only, separate from the live V11+N3 bot. Base V18search, exact N3 SHA256 ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e. All three new search flags default off; default-off depth-8 benchmark exactly matches V18 before timings.

- IIRDepth=5 reduces one ply at non-root nodes outside check with no TT move and nonmate bounds; disabled when solving explicit mate limit. Reduced depth is stored as such.
- FailLowMove=1 remembers the best visited move even when it fails low, for both normal and quiescence TT storage. Existing replacement policy and bounds unchanged.
- LateQuietPrune=1 skips very late quiet non-killer non-TT moves in non-PV nodes at depth <=3 with low static eval and nonpositive history; only after at least one move was searched, not in/giving check, not when explicit mate mode requested, not near mate alpha. Restores position, repetition stack and accumulator before skip. This is intentionally selective and not a proof of minimax.
- leaper-targets.patch is independent deterministic speed change on V19search: precomputed king/knight legal-board destination lists in exact previous direction order. No change to move legality or pruning.

Safety: 32 position/flag combinations, including 50-move limit, terminal, node-limit unwind, legal PV, and full recomputation of NNUE accumulators. No discrepancies.

## Reproduce
Prepare V18 worktree and copy this directory's files into experiment root.
```bash
cp -r v18search v19search
(cd v19search && git apply ../patches/v19-search.patch)
bash build_v14.sh v19search
g++ -O3 -march=x86-64-v3 -std=c++20 -pthread -I v19search/src test_v19_safety.cpp v19search/src/{eval,evaluator,nnue,sha256,position,movegen,search,see,tt}.cpp -o test_v19_safety
./test_v19_safety n3-best-verified.bnn
export BT_NET=/absolute/path/to/n3-best-verified.bnn
export BT_NET_SHA256=ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e
V18_BINARY=v19search/blackthink V18_EXTRA='{"iir":{"IIRDepth":5},"faillow":{"FailLowMove":1},"latequiet":{"LateQuietPrune":1}}' python match_v18.py n3-v19-screen nodes 12000 650 24 iir faillow latequiet
V18_BINARY=v19search/blackthink V18_EXTRA='{"faillow":{"FailLowMove":1},"latequiet":{"LateQuietPrune":1}}' python match_v18.py n3-v19-time clock 3000 730 40 faillow latequiet
cp -r v19search v19leaper
(cd v19leaper && git apply ../patches/leaper-targets.patch)
bash build_v14.sh v19leaper
for b in v19search v19leaper; do g++ -O3 -march=x86-64-v3 -std=c++20 -I "$b/src" test_leaper_v19.cpp "$b"/src/{position,movegen}.cpp -o "$b/test_leaper"; "$b/test_leaper"; done
python benchmark_v19.py 9 10
python benchmark_v19.py 10 10
```
Timing and fixed nodes tested separately; use fresh openings for subsequent confirmation. Exact-patch adoption requires move parity and NPS replication on Ryzen, no gain assumed from Linux Xeon data. No main / bot changes.
