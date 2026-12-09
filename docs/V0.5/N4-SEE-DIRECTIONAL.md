# N4 directional SEE candidate (2026-12-09)

Independent experimental branch from c3faecf19740557668f902b92b8e998c373313f8.
No live bot, production generator, main or training data changed.

Static exchange evaluation (SEE) uses ray masks to find the first blocker instead
of walking squares. Removing a recapturing piece can uncover only the ray
containing it; a non-collinear attacker cannot change slider visibility. The
second variant also precomputes the pawn, knight and king masks, and skips initial
directions without any possible occupied slider. This is a behavior-preserving
candidate, not a new pruning policy or change to evaluation labels.

Reference: unmodified SEE at the base commit. Same compiler, flags, engine source
and verified N3 network (SHA-256
ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e).
On the local test environment Intel Xeon Platinum 8573C, GCC 14.2, O3
march=x86-64-v3:

- Differential SEE on 46,281 positions, 1,358,790 legal moves,
  12,229,110 threshold comparisons and 174,333 exact capture/promotion values:
  zero discrepancies. Both variants passed.
- Depth 8 bench 6 interleaved repetitions per variant, pinned single CPU:
  V1 rays only: median 333,876.5 -> 332,284 NPS (-0.48%).
  V2 rays plus leaper masks and slider eligibility: median 340,891.5 ->
  348,081 NPS (+2.11%). All bench lines excluding timing identical,
  including total 445,544 nodes. V1 not proposed for adoption.
- Native self-play parity, V2, 8 distinct openings, policy 4000/400 nodes,
  16 MB TT, 8 opening plies, sample every 3, 300 ply cap: 918 plies and
  288 samples. Every move, sample, termination and non-timing statistic
  identical between baseline and candidate.

This is a small positive speed pilot, not proof of an Elo gain or Ryzen gain.
The candidate must be benchmarked on the 5700X, with isolated CPU resources,
and pass longer fixed-node parity and timed strength tests before adoption.
Never alter the binary identity or policy of a running frozen campaign.

Reproduce from repository root (Linux with GCC; for Windows adapt compiler paths):

```sh
git show c3faecf19740557668f902b92b8e998c373313f8:src/see.cpp >/tmp/reference-see.cpp
FLAGS="-std=c++20 -O3 -march=x86-64-v3 -DNDEBUG -pthread -Isrc"
g++ $FLAGS -Dsee_ge=see_ge_reference -Dsee_value=see_value_reference -c /tmp/reference-see.cpp -o /tmp/reference-see.o
g++ $FLAGS src/see.cpp src/eval.cpp src/position.cpp src/movegen.cpp tests/test_see_directional.cpp /tmp/reference-see.o -o /tmp/see-parity
/tmp/see-parity
COMMON="src/eval.cpp src/evaluator.cpp src/movegen.cpp src/nnue.cpp src/position.cpp src/search.cpp src/sha256.cpp src/tt.cpp"
g++ $FLAGS $COMMON /tmp/reference-see.cpp src/uci.cpp src/main.cpp -o /tmp/see-base
g++ $FLAGS $COMMON src/see.cpp src/uci.cpp src/main.cpp -o /tmp/see-candidate
python tools/benchmark_see_directional.py /tmp/see-base /tmp/see-candidate /absolute/path/to/N3.bnn 8
g++ $FLAGS $COMMON /tmp/reference-see.cpp src/selfplay_main.cpp -o /tmp/native-base
g++ $FLAGS $COMMON src/see.cpp src/selfplay_main.cpp -o /tmp/native-candidate
python tools/check_native_see_parity.py /tmp/native-base /tmp/native-candidate /absolute/path/to/N3.bnn
```

See the two JSON files alongside this report for raw benchmark observations.
