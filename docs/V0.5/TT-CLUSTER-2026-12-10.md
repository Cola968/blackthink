# Experimental full-key TT cluster / prefetch

Base 066b91ea65f4c5e27de0b147f6e58e25cdc042d4.
Four 16-byte full-key records are aligned to a 64-byte cacheline. Same total
entries per MiB. Prefer same key, empty way, then age/depth replacement.
Probe, hashfull, clear and mate score contract retained. This is intentionally
single-threaded; no shared TT or SMP change, no claim of race safety.

Collision, eviction, same-key depth, generation, clear, zero key and mate tests
passed with prefetch both off and on. Build/test used g++, not owner Windows.
11 fixed-depth-5 traces on the N3 net matched exactly between prefetch OFF
and ON. A single timing sample was slower with prefetch; default stays OFF.
Cluster vs old TT changes the search; do not require exact node parity.
No strength acceptance. CMake option BT_TT_PREFETCH defaults OFF; CMake itself
was unavailable here, direct g++ build verified. Compare cluster alone on N4,
then prefetch alone. Require regression and time-control SPRT; design actual
thread-safe table before combining with lazy SMP.
