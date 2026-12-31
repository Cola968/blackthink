# Moves and real results as extra teachers (owner's proposal 31.12., decided 31.12. 11:00)
Reason: the loss analysis puts evaluation errors first (41 %), and all our nets learn from the search score alone. The best move is a second signal from the same search; the real result is the only signal not made by our own evaluation.
Limit: the best move also comes from our own net. It can add detail about threats and plans, but it cannot correct errors the search shares. Only results can.

## 1. Data, from tonight (bt_gen13, done and tested)
- `.btd` unchanged (32 bytes, no free byte). New file `.bmv` next to it, same order, 8 bytes per row: best u16, played u16 (0 = position was never in a game), depth, flags (1 check, 2 capture, 4 promotion, 8 stale, 16 full game, 32 search position), check byte over the position, version 1. Move = from | to << 6 | flags << 12.
- `pol-train-* / pol-val-*`: positions the value data leaves out (side to move in check, best move a capture or promotion). Without them the policy would only learn quiet moves. About 40 % extra rows, no extra search. No value trainer reads these files.
- 30 % of the r/s/e games are played to the end by the rules (flag 16). Cost: 1.84 instead of 1.60 searches per row when all games are played out, so about 4 % throughput at 30 % (small sample). The flagged games are the only unbiased sample of results: among the other games mostly draws reach a natural end.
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
