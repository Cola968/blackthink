# Search architecture review (N6, night, code reading only, nothing run)

No strength claim is made for any option. All options default off (default search byte-identical to RC1 by construction; bench-5 signature 34018 to be re-checked with one cheap run tomorrow).
Source: worktree bt-s1, branch claude/n6-search-candidates (uncommitted edits in src/search.cpp, search.hpp, uci.cpp; syntax-checked only).

## Options
| Option | What it does | Risk |
|---|---|---|
| TTEval (new) | In negamax, a non-mate TT score (EXACT, or LOWER above / UPPER below the static eval; no excluded-move nodes) replaces the static eval for pruning (RFP, razor, NMP gate, futility, probcut SEE). `improving`, hindsight and the eval stack keep the plain static eval. TT entry is full (16 bytes), so no static eval is stored; the score is reused only. | More pruning on shallow/stale hash entries (no depth test); could shift node counts; stale scores from other halfmove context. Medium. |
| ImprovingFallback (new) | If ply-2 was in check (no eval), compare with ply-4 instead of declaring "not improving". | Low; only changes LMP/LMR-adapt/RFPImp behaviour after check sequences. |
| RFPImp (existing, verified) | RFP margin uses depth-1 if improving. Return value uses the same margin, consistent. Note: at depth 1 and improving the margin is 0 (prune when eval >= beta). Standard (Stockfish does likewise) but aggressive; guard_king_pressure==2 branch still uses full depth (irrelevant, guard off). No bug proven. | Medium. Consider a variant clamping rfp_d>=1 if it fails. |
| NMPEvalR (existing, verified) | R += min((eval-beta)/r, 3), eval>=beta guaranteed by the gate so the term is >= 0. Depth>=10 verification uses depth-R: min depth-R is 10-(3+1+3)=3, safe. No bug. Try r=200 and 100. | Low-medium. |
| LiteLegal (existing) | Skips has_legal_move on TT cutoff / RFP return. Sound: a stored cutoff or non-in-check static node implies a legal move except stalemate (hash is a deeper-search result of the same position; collisions aside). Small risk: stalemate returned as a score at RFP (static eval >= beta+margin while stalemated). Not proven a bug, tiny. | Low (speed only). |
| QStaleLazy (existing) | qsearch skips the stalemate probe if side has non-pawn material. Stalemate with a piece is possible but very rare (blocked K+minor endings); qsearch would then stand pat instead of returning 0. Approximation, not a provable bug. | Low. |

No provable bug found in the existing candidates, so no fixes were made to them.

## Codex branches reviewed (names/logs only, read-only)
Local: codex/n4-supervisor-repair. Remote of interest: codex/n6-h512-search-diagnostics (CorrHist reliability weighting doc), codex/v14-search-experiments (deferred-legal-check patch), codex/v19-search-ordering, codex/v16-speed-search, codex-n6-time. Not reviewed line-by-line in this quiet pass.

## Test plan (tomorrow, A8F, one factor at a time)
1. Bench sanity (seconds): default build bench-5 nodes == 34018; each option on gives a different, deterministic count and no crash.
2. One-factor screens, 3+0.03 vs defaults, SPRT[0,15]: TTEval=1; ImprovingFallback=1 (only meaningful with LMP/LmrAdapt/RFPImp, so also run it paired with LmrAdapt=1 vs LmrAdapt=1); RFPImp=1; NMPEvalR=200.
3. IIR=1 confirmation at 10+0.1, >=400 pairs (SPRT[0,10] or fixed 400+ pairs), same opening book, same binary pair.
4. Combination test: IIR+ContHist+LmrHist+LmrAdapt vs defaults at 3+0.03; if an option from step 2 passes, add it. Then 10+0.1.
5. Closed, do not retry: TMStopPct, TMMtg, CorrHist, CaptHist.

## Compute estimate
Each 3+0.03 SPRT: roughly 1-3 h at the current concurrency (300 pairs took the undecided IIR run; H0 cases end sooner). Step 2: 4-5 runs; step 3: about 3-5 h; step 4: one 3+0.03 plus one 10+0.1 run. Total about one night if run sequentially at the calibrated concurrency.
