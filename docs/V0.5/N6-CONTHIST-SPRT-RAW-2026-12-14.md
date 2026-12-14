# ContHist SPRT vs N5.1+C_R2 – raw-data documentation (Claude, 2026-12-14)

Source (read-only, Codex' files): `blackthink-publish\_n6-acceptance\search-sprts\ContHist-N5.1-C_R2-3+0.03.jsonl`
(sha256 `a2b8f1b2cf115119b9be8cc7e22c56ce376a6b2f951e676e422784af906539dc`; last write 2026-12-14 13:20:39) and the matching `.pgn`.

| item | value |
|---|---|
| time control / conditions | 3+0.03, claim_draw=False, Threads=1, Hash=128, balanced_8ply openings (400 pairs max) – taken from the sibling CorrHist SPRT log; no ContHist `.log` exists |
| bounds (assumed, same as sibling CorrHist) | elo0=0, elo1=10, alpha=beta=0.05 → LLR bounds ±2.94 |
| pairs | 400 / 400 (idx 0…399, complete, pair cap reached) |
| pentanomial (0 / .5 / 1 / 1.5 / 2 pts) | 17 / 95 / 179 / 95 / 14 |
| score | 397 / 800 = 49.6 % |
| Elo | **−2.6, 95 % CI [−17.7, +12.5]** |
| LLR (0,10) | **−1.28**, inside (−2.94, +2.94) |
| forfeits | 1 entry, by the **baseline** (none by the candidate) |
| decision | **none → INCONCLUSIVE.** ContHist is **not adopted**. No strength claim. |

Computed with `tools/sprt.py` `Stats` from the raw pair records; there is no Codex stop report/JSON state for this match.
The pair-cap end without H0/H1 is classified INCONCLUSIVE as mandated.

## Correction to my earlier report
The H512-25M vs N5.1 match (`H512-25M-vs-N5.1-C_R2-3+0.03.jsonl`, 213 pairs, 245/426 points = 57.5 % = **+52.6 Elo, H1**, last write 10:55) is a
**finished H1 decision**, not an aborted run. I had wrongly guessed "no conclusion". The result is preserved unchanged.
