# V20 fast kernels for the locally recovered V11 source

No live deployment. This is a separate patch against the local V11 source snapshot, not an assertion that it is byte-identical to the active Windows V11 commit. Verify the SHA256 of each affected source against v11-base-sources.sha256 before applying; if different, manually port and repeat every gate. Never apply on top of active production in place.

Patch retains V11's search heuristics, options, and N3 evaluation. It ports the virtual occupancy legal test, ordered move geometry, fast non-stalemate proof, directional SEE, integer NNUE kernels and already-known check state, and defers redundant legal-existence tests to early-return paths. No pruning policy or training data changed.

Single-thread Xeon Platinum 8573C, identical fixed-depth search outputs / nodes:
- depth 8, 6 interleaved repetitions: 2,184,039 → 3,030,911 median NPS (+38.8%).
- depth 9, 8 interleaved repetitions: 2,282,109 → 3,122,260 median NPS (+36.8%).
- 64 independent opening FENs at 8k nodes: exact depth, score, node count, PV, best move (excluding timings).
- V11 search/perft suites passed. NNUE A2 random-network format and scalar/AVX2/incremental parity tests passed.
- SEE differential test: 158,164 positions, 3,229,805 checks, identical digest.

Reproduction: copy local V11 source to both v11v20base and v11fast20. Verify hashes, apply patches/v11-fast-kernels-experimental.patch in v11fast20. Build both with build_v14.sh using identical flags. Run benchmark_v20_v11.py and check_v20_v11_parity.py under exact N3 net hash.
For live promotion: repeat on actual source commit, Ryzen, full tests and reliable time-paired acceptance before replacing existing engine; finish active games first, single bot connection only. N4 production unaffected.

Direct time pilot, 3+0.03 s, 24 new color pairs: 48 attempts, W/D/L [21, 10, 16], 1 unfinished, 23 complete pairs, relative Elo +30.3 (95% pair-bootstrap -53.3 to +109.2). Independent game legality/outcome verification passed. Exploratory, not a release gate.
