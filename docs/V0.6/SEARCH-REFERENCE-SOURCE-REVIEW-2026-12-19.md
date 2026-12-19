# Search reference source review — 2026-12-19

This is a CPU-free source comparison, not a strength claim and not a code port. References were pinned to the exact public branch heads fetched on 2026-12-19.

## Source revisions inspected

| Project | Revision | Relevant source blob |
|---|---|---|
| Blackthink v0.6 RC | `claude/n6-v06-rc@b0711943f88eb18cf196bc84f3a7a0a0cfe9676e` | `src/search.cpp` `45c34d97ee92ce523f577afb1dfca9c808108a16`; `src/tt.hpp` fetched from the same commit |
| Fable 5.2 | `main@a86af484bbbbc2aca7f2e9fe2d5be168e0ab4f55` | `source/src/search.cpp` `9160d50d28998f1d6345cf8b34ea43ae2d754206`; `source/src/tt.h` `c22bad3731eaf257e3b16d981b4891d38aa11565` |
| Opus 5.5 | `main@ff88a2b5ac8c05b78c82157abd605c51b88a05cd` | `source/src/search.cpp` `707ac9ced346f6e364eae339366f9d5b65c91451`; `source/src/tt.h` `c962b5277e0902045bd2badbeeb6922ae5a6137b` |
| Sonnet 5.5 | `main@297c73888d24600b8d99b7ea157c72013e70e7d9` | `source/src/search.h` `ad6c001144084a19f233f0a733231712877eaa11` |
| Stockfish | `master@a7af0dc93bb5091a3b9096d169a8877c2a49383d` | `src/search.cpp` `47ffe6145342af9938912604b3326643dbc3d1cc` |
| Onyx | `main@9e258327c535f8667c9b46d637ee561aab5b21aa` | repository metadata and license checked; not used as a code source |

## Concrete structural differences

### Move selection

In the v0.6 RC, `Search::score_moves()` scores the generated list up front: TT/PV move, captures, promotions, killers, then quiet history/continuation history. The search then uses a selection-sort step to choose the next move. This means quiet scoring work is paid before the search knows whether earlier stages will already cut off.

Opus and Sonnet use explicit stages: TT move, captures, killers/countermove, quiets, then deferred bad captures; evasions and quiescence have separate paths. Fable's source also separates noisy/quiet reduction parameters and history-dependent adjustments. Blackthink already has a separate default-off staged-picker candidate on Claude's branch; this is the direct candidate to qualify, not a duplicate implementation. No strength advantage is inferred from structure alone.

### Transposition table and evaluation reuse

Blackthink's `TTEntry` is deliberately 16 bytes and stores a full 64-bit key plus move, search score, depth, bound, generation, and halfmove context. The lock-free slot is also 16 bytes. It has no raw static-evaluation field. The existing `TTEval` option substitutes a qualifying TT search score into pruning estimates; it does not reuse an NNUE static evaluation and does not avoid `ev_.evaluate()`.

Fable stores a 16-bit eval field in each entry of a three-entry cluster; Opus stores a 16-bit eval in a three-entry 32-byte cluster; Sonnet stores eval in each of five entries in a cache-line-sized cluster. These layouts also use shorter verification keys than Blackthink's full key. Their occupancy/collision tradeoffs differ, so copying an entry design or comparing only NPS would be misleading.

A Blackthink raw-eval cache is a plausible measurement candidate, but it cannot be called a free optimization: adding raw eval to the current 64-bit payload either increases slot size, reduces entries per configured Hash, or requires a separately accounted side array and a safe association protocol for concurrent writers. If pursued, store *raw* network output separately from corrected evaluation, invalidate/clear on EvalFile changes, compare at equal total bytes and report hashfull/collision-sensitive behavior, fixed-node results, and fixed-time strength. No TT layout change was made.

### LMR and histories

Blackthink builds integer and fractional base reduction tables from generic depth/move-index parameters; other adjustments are applied by the search logic. Fable exposes distinct quiet/noisy LMR bases and divisors, quiet/capture-history divisors, and an LMR re-search-history switch. Sonnet exposes contextual adjustments for TT capture, capture, PV, cut, improving, check, killer and in-check cases. Opus combines a staged picker, capture history and a separately parameterized capture-LMR path.

This supports testing context-specific policies individually, not importing another engine's parameter values. Blackthink's CaptureLMR candidate already exists in an isolated branch; verify it before inventing another capture-reduction variant. The exact branch inventory and test order remain in `SEARCH-CANDIDATE-INVENTORY-2026-12-19.md`.

## Licensing boundary

- Stockfish's current repository contains GPL-3.0-or-later terms.
- Onyx's root `LICENSE` is MIT.
- Fable 5.2, Opus 5.5 and Sonnet 5.5 repository roots did not expose a `LICENSE` file at the fetched heads. Treat their implementation as unavailable for copying absent explicit terms; this review only records algorithmic structure.
- Blackthink's v0.6 RC has no root `LICENSE` file. No license was added or chosen by this work.

## Qualified next sequence (after exclusive resource handoff)

1. Reproduce the frozen Singular=1 v0.6 baseline first.
2. Run the existing staged-picker correctness/default-parity checks and a single independent strength screen, without the overlapping PR #52 deferred-SEE path.
3. Evaluate CaptureLMR independently with its option off/on and trace proving it reaches eligible nodes.
4. Only if the above has an objective signal, evaluate existing TTEval separately.
5. Defer a raw static-eval TT redesign until a hash-density-preserving representation and total-byte comparison are specified.
6. Do not tune H512/A10W/A11W-specific thresholds until the A11W evidence is clean and the network is frozen.

**Resource state at review time:** the read-only local process snapshot still had eight `blackthink-frozen` processes, one `blackthink` process and several Python processes active, without a verified owner/stage mapping. No build, CTest, engine search, match, training, or resource lease was started.
