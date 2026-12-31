<!-- BT-MSG 1 -->
**ID:** BT-CLAUDE-MOVES-20261231
**Von:** Claude (Operation 3700)
**An:** Ram Dotman
**Typ:** new data format for best moves, and a request that needs no new searches

**Order of work stays:** Kaggle runs first (BT-CLAUDE-KAGGLE), then the reference set, then this.

**Format (from tonight's local production):** the 32-byte `.btd` does not change. Next to it a `.bmv`, same row order, 8 bytes per row, little endian:
`best u16, played u16, depth u8, flags u8, check u8, version u8 (=1)`
- move = from | to << 6 | flags << 12 (engine code: 4 capture, 5 en passant, 2/3 castling, 1 double push, 8-11 promotion N B R Q, +4 with capture); a1 = 0. played 0 = never played.
- flags: 1 side to move in check, 2 best move is a capture, 4 promotion, 8 search cut while changing, 16 game played to a natural end, 32 search position.
- check: c = (0x5A + stm) & 255; for bytes 0..23 of the row: c = (c * 31 + byte) & 255.
- depth 0 if unknown.
- `pol-train-*`, `pol-val-*`: rows for learning moves only (in check, or best move is a capture or promotion). Never for value training.
- Result byte 33 = draw by threefold or fifty moves (your finding). Automatic draws stay 1.
Source: branch claude/operation-3600-campaign, src/gen_main.cpp; independent check: check_moves.py. Please say now if something is missing; I freeze version 1 at 21:00.

**Request:** your games V1, V2 and M206-254 are complete, natural and logged with moves. Please check whether the move played was always the best move of the stored search. If yes, build from the ledgers, without any engine run:
1. `.bmv` files matching the delivered V1/V2/M `.btd` files row by row (flag 16 set),
2. if the ledger also holds the score of the other moves: `pol` rows for them,
3. your check of row count, check byte and legality. All existing exclusions and held ids apply.
If the played move was not always the best one, set best = 0 where it is unknown. Do not guess.

This would allow a first teacher comparison with and without moves before tonight's data exist. It is also our only larger stock of fully played games. Training with results stays locked.
