# N4 SPSA expansion
23 extra numeric parameters in time, history, LMR and aspiration; defaults
preserve existing formulas. Real UCI spin options only; no placeholder features
or duplicated NMP parameters. Combined with the separate 16-parameter staged
configuration (#30), there are 39 candidates, not 50+ proven knobs.
Actual N4 depth-8 benchmark is unchanged at 363165 nodes on the integration
base. Feature-gated parameters require the corresponding winning option first.
Tune one group at a time, validate independently at STC then LTC on the same
network, book, threads and hash with paired openings and claim_draw=False,
Syzygy disabled. Do not select based on the training games. The grouped
Python runner is not a fastchess SPSA implementation; independently audit
the final options with fastchess. Time parameters must use wall-clock matches.
