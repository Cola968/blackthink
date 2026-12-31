# Moves and real results as extra teachers (owner's proposal 31.12., decided 31.12. 11:00)
Reason: the loss analysis puts evaluation errors first (41 %), and all our nets learn from the search score alone. The best move is a second signal from the same search; the real result is the only signal not made by our own evaluation.
Limit: the best move also comes from our own net. It can add detail about threats and plans, but it cannot correct errors the search shares. Only results can.

## 1. Data, from tonight (bt_gen14, done and tested)
- `.btd` unchanged (32 bytes, no free byte). New file `.bmv` next to it, same order, 8 bytes per row: best u16, played u16 (0 = position was never in a game), depth, flags (1 check, 2 capture, 4 promotion, 8 stale, 16 game ended in mate, stalemate or dead position, 32 search position, 64 game drawn beforehand for the never-adjudicated sample), check byte over the position, version 1. Move = from | to << 6 | flags << 12.
- `pol-train-* / pol-val-*`: positions the value data leaves out (side to move in check, best move a capture or promotion). Without them the policy would only learn quiet moves. About 40 % extra rows, no extra search. No value trainer reads these files.
- 10 % of the r/s/e games are played to the end by the rules (flag 64). Cost: 1.84 instead of 1.60 searches per row when all games are played out, so about 1.5 % throughput at 10 % (small sample). The flagged games are the only unbiased sample of results: among the other games mostly draws reach a natural end.
- Draws by threefold repetition or fifty moves: result byte 33.
- Checks: same seed, 6,031 rows of old and new generator identical except byte 26 of 740 rows (1 -> 33); 19,930 stored moves legal with correct flags; no loss of speed; move files survive the merge; test_wdl.py passes.
- Played = best today. Both are stored, because a later generator may play varied moves.

## 2. Teacher with and without policy (stage P1)
Best design of stage 1, same rows, same steps, two seeds each:
| arm | extra target |
|---|---|
| P0 | none |
| P1 | best move (from-square, to-square; only squares of own men allowed), loss weight fixed on a small separate run |
| P2 | control: same head, moves shuffled among positions. Shows whether P1 gains by knowledge or only by the extra head |
Judge: value error on the same exam, and real results on Ram's reference set. P1 goes on only if it beats P0 and P2 by more than the gap between two seeds. The hit rate of the best move alone is no success.
xl.py stays untouched while the pilots run; own program xl_policy.py.
## 3. Transfer
The playing net keeps its shape: it gets only the better values of the teacher, no policy output (costs speed; the search has its own move ordering). Decision by games.
## 4. Later, in this order
1. Softer move labels: value of every legal reply from the teacher on the GPU, turned into probabilities. No extra CPU search. Several searched alternatives only for a small sample as a check.
2. Results in the target (P1 + 10-30 % results of full games) once the lock is lifted.
3. Budgets like KataGo: play most moves cheaply, search and store only some positions deeply. Pays off when results are used, because it gives more games per hour. For pure score labels it gains little.
4. Gumbel AlphaZero is made for tree search with few simulations; nothing to take over into alpha-beta now.
## 5. The cycle
teacher -> playing net -> data -> next teacher. Safeguards: a generation counts only if it beats the previous one at 5+0.05 and 20+0.2 in fresh games; external opponents every generation; part of the older data stays in; natural results as a judge the cycle cannot influence; stop and look for the cause after two generations without external gain.

## Corrections and measurements 31.12. 11:15
**Two faults in bt_gen13, found by Ram's review before any production, fixed in bt_gen14:** the flag for a full game was set before the end was known (now 16 = natural end, 64 = sample), and the best move of the last position of an adjudicated game counted as played (now played = 0). Rows identical to bt_gen13 at the same seed; check_moves.py tests both rules.

**Ram's complete games (ram_moves.py, 1,200 games of V2 and M, 163,779 searched moves):**
| | V2, 1,000 games | M, 200 games |
|---|---|---|
| best move proven (record complete, full budget, not protected) | 127,357 of 134,265 (94.9 %) | 27,883 of 29,514 (94.5 %) |
| of these check, capture or promotion | 35,423 (28 %) | 6,959 (25 %) |
| natural end by the rules | 1,000 | 200 |
| our win rule (4 plies over 1,000) would have been wrong | 0 of 699 | 0 of 93 |
| our draw rule would have been wrong | 1 of 252 | 0 of 89 |

In 16 V2 games searched again on 30.12. all 2,588 played moves were the best moves of our engine. V1 (94 thousand games): records not seen by me, nothing assumed.
**Consequence, corrects my earlier view:** adjudicated wins are almost always the result the same engine would have reached (792 of 792; 95 % limit of the error about 0.4 %, at 10,000-20,000 nodes, both sides the same net). So the 82 % adjudicated results are not wrong labels; playing out adds little new information. What a result adds over the score is the outcome of the whole game from an EARLY position. Both sides share the same blind spots, so results of games against different own nets would be more independent. Share of played-out games reduced from 30 to 10 % as a standing check. The lock stays until all conditions are met.

## Comparisons, fixed before any result
Same rows, order, steps, two seeds; value rows of every batch identical in all arms.
**Stage P1:** P0 none, P1 real moves (quiet rows), P2 shuffled moves. **Stage P2, tactics:** P3 = P1 + sharp positions, move target only, as an extra part of the batch; P4 = P3 with their search score also in the value target, 10 % of the value rows. Value error is reported separately for quiet and sharp exam rows. If the quiet error of P3 or P4 is worse than P1 by more than the seed gap, the extra positions stay out.
**Stage W, only after the lock is lifted:** two by two (moves no/yes x results no/yes) plus shuffled results as a control. Results only from rows with proven provenance.
**Judge for all:** real results of Ram's reference set and, for the best arm, distillation and games. Several arms = several chances for luck: the winner is trained again with a third seed before anything is built on it.

## Games between different own nets (owner's interest, 31.12.)
Aim: results that do not share one net's blind spots. Order: (1) measure first how different our nets really are: share of positions where two nets of equal strength differ by more than 0.15 expected points, G3 / G4 / H512 / H1024 / attack nets from scratch (thr19). Nets trained from one another on the same labels may be too similar. (2) Fully played games between the most different pair, each opening with both colours, against the same number of games of one net with itself. (3) Does the result of mixed games contradict the score more often than in self-play? If not, there is no new information and the idea ends there. (4) Only then generator with two nets. Games against a clearly weaker net are no use: the stronger side wins, whatever the position.
