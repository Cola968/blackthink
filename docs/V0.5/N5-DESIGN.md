# N5 design: pawn-pair features first, threat inputs second (design only; no Elo claim)

Status 2026-12-09. Nothing here is implemented or measured. Own definitions, no code or nets from other engines. Reference point in public sources: Stockfish 18 reports threat
inputs as part of its SFNNv10 architecture (self-reported gain of up to 46 Elo against Stockfish 17); the isolated effect of threats is not published in the sources I found.
Blackthink must measure its own effect.

## Why not threats first
Threat inputs enumerate attacker -> victim relations. Every slider move changes many attack rays, so one move can change dozens of features: the incremental update stops being
"2 rows added/removed" (today: `update_avx2` with <= 4 rows) and becomes O(attack-set changes). On this hardware (AVX2, one search thread per core) the NPS cost is real, the training cost
grows with the feature count, and it needs a new BTNN version, trainer, exporter, engine update logic and Finny/refresh handling. The expected gain per implementation-hour is lower than
for the pawn-pair set, which exercises the same plumbing (new feature set id, variable active-feature count, new refresh rules) with a tiny update cost.

## Step 1: BT-A3 = BT-A2 + pawn-structure features (feature set 3)
Added to the 8 x 768 king-bucketed PSQ block, all relative to the perspective (own = side whose accumulator is updated), un-bucketed (no king dependence), so they train with every position:
| group | definition | count |
|---|---|---|
| defended pawn | own pawn on a square (rank 2-7, 48) defended by an own pawn; per colour | 2 x 48 = 96 |
| phalanx | own pawn with an own pawn directly beside it (the pair is keyed by the left-most square, 7 files x 6 ranks) | 2 x 42 = 84 |
| passed pawn | own passed pawn on a square (48) | 2 x 48 = 96 |
| total extra | | 276 (feature index base 6144) |
Update rule: only moves that move, capture or promote a pawn, or capture a pawn en passant, can change these features; the engine recomputes the (small) pawn-feature set of both colours
from the two pawn bitboards before and after and adds/removes the difference (typically 0-6 rows). Cost = a few popcount/bitboard operations plus <= ~6 extra row updates on pawn moves only.
Training side: a 276-row extension of the feature table (`nf = 6144 + 276`); the A2 -> A3 widening is exact (new rows zero).
Acceptance (all needed): (a) engine/trainer parity test, 0 incremental/refresh mismatches (like `test_nnue_kb`); (b) NPS cost measured with `bench_nnue_a2`-style benchmark; (c) a trained A3 arm
against its A2 arm of the same width, same data and recipe (Codex GPU), SPRT at equal nodes AND equal time; adopted only if the equal-time result is positive.
Risk: pawn-structure information is partly learned by deeper layers from PSQ already, so the gain may be small; that is exactly what the A/B test decides.

## Step 2 (only after step 1 is measured): threat inputs
Candidate own definition: for each own-perspective pair (attacker type 6, victim type 6 incl. king) and victim square 64 (relation "attacker of that type attacks the piece on that square"), x 2 attacker colours
= 4,608 features, un-bucketed. Update rule: for the moved piece recompute its attack set; for sliders whose rays are opened or blocked by the move (from/to squares), recompute those sliders only.
Open questions to settle by measurement before any trainer work: average feature changes per move (profile on real games), accumulator update cost vs the +8 % NPS loss already seen for A2 at H128/H256,
and whether a smaller set (only attacks on pieces of value >= knight) keeps most of the signal.

## What is already ready to test on the GPU side (Codex)
A2-scratch, A2-mat-scratch, A2-factor, A2-mat-factor (feature factorization), A2-pairwise / h256 / h512 variants: `tools/n4_make_recipes.py`. Factorization and pairwise are verified by parity tests (see `docs/test-logs/v0.5/n4/`); their Elo is not known.
