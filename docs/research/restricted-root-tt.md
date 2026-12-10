# Restricted-root TT isolation

Base: `f1ba35b1a310f4b1ac19bf691c8726d36d6e023b` (TT clock safety). A `go searchmoves` root may be a strict subset of the legal moves; its score and best move cannot be published as a full-position TT bound. Suppress root TT writes and root correction-history training for restricted searches; ordinary child positions remain eligible.

Regression: force `d1a1` in a position where `d1d8` mates. The legacy search publishes an exact non-mate root entry and overwrites an existing exact mate entry (four failing assertions across eager and lazy legality). Both assertions pass after the change; the unrestricted search still finds mate in one and publishes the correct entry.

Validation: GCC 14.2.0, C++20, `-O3 -DNDEBUG -pthread -Wall -Wextra`, Linux isolated workspace, one engine search thread, default 16 MiB hash. CMake unavailable, built directly with g++. Search, TT-clock, perft and UCI test executables pass. Classical bench 8: 483,675 nodes both before and after. No Elo claim; not deployed.
