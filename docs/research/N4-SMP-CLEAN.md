Stack on the Syzygy root port. Includes #24/#25 AVX2 + lazy evaluator source and
#26 64-byte TT cluster candidate exactly as a combined reference, not a claim
that either is accepted. #23 LazyLegal and #27 PGO remain independent.
Threads=1 is default. Cluster payload is still 4 full keys/64 bytes. A separate
4096-element cache-line-aligned striped atomic_flag lock array serializes
reads/writes/replacement/hashfull only during SMP; no torn key/score or XOR
collision assumption. Single thread bypasses lock. Resize/clear/configuration
only after UCI stop/join; generation set before starting helpers.
Each worker owns Search, history, evaluator/dirty stack/Finny state, shares
immutable net and guarded TT only. Main alone emits UCI info and chooses
bestmove. Odd helpers may search depth+1 with alternating depths; joins on
stop, no extra info. Fixed nodes, mate and restricted root use one thread to
preserve budget and searchmoves semantics. Intermediate info nodes refer to
main worker; returned SearchResult nodes sum all workers after join.
This is correctness-first, NOT a proven speed gain. Stripe collisions may cost
NPS. Benchmark 1 vs 4 vs 8 vs 16 equal time, identical CPU affinity and hash.
Linux test: 160k contended store/probe attempts no incorrect payloads; actual
N4 1/4/8 search legal. Exact eight bench rows equal combined single-thread
reference: 363171 nodes. Linux TSan passed (contention and 1/4/8 actual N4 searches); Windows stress remains; no Elo claim.
