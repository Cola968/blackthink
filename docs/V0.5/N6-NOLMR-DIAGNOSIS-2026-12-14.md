# No-LMR diagnosis of the H512 gross misses (Claude, 2026-12-14)

Tool `tools/n6_nolmr_diagnosis.py`; engine = Codex' diagnostic build 39a11889… (`DiagNoLMR`), nets H512-25M (A0) / ×0.78 (B0), Threads 1, Hash 128, **Move Overhead 0**, fresh game state per search; Stockfish reference/loss from the existing `n6-diagnosis/` data (assessment only). **Switch verification:** on idx 138 DiagNoLMR=1 reduced positive LMR reductions from 154 to 0 (default LmrFrac). Traced runs reproduced the untraced bestmove and node count in 44/44 cases. Raw: `n6-diagnosis/nolmr.json`. Cases: A0 25, B0 19 positions with a gross miss at 25k (diagnosis build default search is not bit-identical to the production exe in 3 of these: default@25k already non-gross).

## Results (non-gross = Stockfish loss < 150 cp)
| | A0 (25 cases) | B0 (19 cases) |
|---|---|---|
| default search @100k nodes | 16 non-gross | 10 |
| No-LMR @25k | **6** (+2 with moves outside the reference list, loss unknown) | **3** (+3 unknown) |
| No-LMR @100k | 12 | 10 |
| neutral-perturbation noise floor @25k (control) | 12 %/run ≈ 3 expected | 9 %/run ≈ 1.7 expected |
| No-LMR@25k reaches lower depth than default | 22/25 | 17/19 |
| reference move LMR-reduced at root in the traced default run | 17/25 | 16/19 |

Binomial p vs noise floor for No-LMR@25k: A0 0.07 (confirmed 6) … 0.007 (if the 2 unknown are rescues); B0 0.24 … 0.005 → **inconclusive, a weak signal at best**.

## Separation of causes
1. **Budget/depth problem (dominant):** default search @100k resolves 16/25 (A0) and 10/19 (B0), 21/25 and 17/21 at 500k (earlier report). No-LMR is **worse** at 100k than default for A0 (12 vs 16) → LMR is needed; the misses are not "LMR is generally too strong".
2. **LMR of the reference move is not the mechanism in Codex' strongest leads:** idx 138 (ref b5d3 reduced 2→1 at depth 5–6), 251 (ref d8c8 reduced 1–2), 149 are **not** rescued by removing all LMR at 25k (138: f7f5 / b5e2, 251: e6b3, 149: h2h3). They are resolved by 100k default (138, 251) – i.e. by search depth, not by the absence of the reduction. The reduction is *present*, but its removal does not change the root decision within the budget (No-LMR reaches depth 5–6 instead of 7).
3. **Cases where No-LMR@25k does rescue** (A0 13, 66, 295, 302, 318, 416; B0 295, 302, 464): in 6 of 9 the reference move was **not** LMR-reduced at the root, so the rescue comes from changed subtrees, not from the reference's own reduction → consistent with tree perturbation (noise-floor-like) rather than a faulty reduction rule. Only 302 and 318 (A0) combine "reference root-reduced" with a rescue.
4. **Strict criterion** "No-LMR@25k non-gross AND default@100k bad AND reference root-reduced": **0 cases** in A0 and B0 → no case isolates LMR as the cause.
5. **Persistent (not resolved by either, default@100k bad & NoLMR bad):** 11/25 (A0), 8/19 (B0) – includes 169, 196, 209, 442, 148, 49, 466 (A0). These need deeper reference analysis; not explained by LMR, RFP, or budget up to 100k.

## Verdict
- **No search algorithm defect is demonstrated** (no illegal/skipped moves, no re-search failure, no rule whose removal consistently fixes the cases).
- Most misses = ordinary depth/budget sensitivity of the root decision at 25k/12 ms; LMR contributes at most in a minority of cases at around the noise-floor level.
- Open: the persistent cases (D vs F), and whether H512's weaker ordering/aspiration behaviour (idx 13: fail-high at depth 7 re-search flips root) matters; no evidence beyond Codex' single trace.
- Not tested: LMR *strength* variants (LMRBase/LMRDiv) – no arbitrary parameter changes made.
