#include "movegen.hpp"
#include "attacks.hpp"

namespace bt {
namespace {
using att::bit;
inline int pop(U64& b) { const int s = __builtin_ctzll(b); b &= b - 1; return s; }

inline void add_promos(MoveList& out, int from, int to, bool cap) {
  for (int i = 3; i >= 0; --i) out.add(Move(from, to, (cap ? PROMO_CAP_N : PROMO_N) + i));
}

// Strictly legal moves. TACT: captures, en passant and all promotions; QUIET_: everything else.
template <bool TACT, bool QUIET_, bool NOCHECK = false>
void gen(const Position& pos, MoveList& out, U64 known_pins = 0) {
  const Color us = pos.side, them = ~us;
  const U64 occ = pos.occupied(), enemy = pos.occupied(them), empty = ~occ;
  const int k = pos.king_sq(us);
  const U64 checkers = NOCHECK ? 0 : pos.attackers_to(k, occ) & enemy;
  U64 kt = att::T.king[k] & ~pos.occupied(us);
  if constexpr (!TACT) kt &= empty;
  if constexpr (!QUIET_) kt &= enemy;
  while (kt) {
    const int to = pop(kt);
    if (!(pos.attackers_to(to, occ ^ bit(k)) & enemy & ~bit(to))) out.add(Move(k, to, (enemy & bit(to)) ? CAPTURE : QUIET));
  }
  if (checkers & (checkers - 1)) return;  // double check: king moves only
  U64 target = ~U64(0);                   // squares that answer a single check
  if (checkers) target = checkers | att::T.between[k][__builtin_ctzll(checkers)];
  const U64 pinned = NOCHECK ? known_pins : pos.absolute_pins(us);
  const U64 want = (TACT ? enemy : 0) | (QUIET_ ? empty : 0);

  auto put = [&](int from, U64 to_set) {
    if (pinned & bit(from)) to_set &= att::T.line[k][from];
    U64 caps = to_set & enemy, q = to_set & empty;
    while (caps) out.add(Move(from, pop(caps), CAPTURE));
    while (q) out.add(Move(from, pop(q), QUIET));
  };
  for (U64 b = pos.pieces(us, KNIGHT) & ~pinned; b;) { const int s = pop(b); put(s, att::T.knight[s] & want & target); }
  for (U64 b = pos.pieces(us, BISHOP); b;) { const int s = pop(b); put(s, att::bishop(s, occ) & want & target); }
  for (U64 b = pos.pieces(us, ROOK); b;) { const int s = pop(b); put(s, att::rook(s, occ) & want & target); }
  for (U64 b = pos.pieces(us, QUEEN); b;) { const int s = pop(b); put(s, (att::rook(s, occ) | att::bishop(s, occ)) & want & target); }

  const U64 pawns = pos.pieces(us, PAWN), last = us == WHITE ? att::RANK_1 << 56 : att::RANK_1;
  const int up = us == WHITE ? 8 : -8;
  auto shift = [&](U64 b) { return us == WHITE ? b << 8 : b >> 8; };
  auto pin_ok = [&](int from, int to) { return !(pinned & bit(from)) || (att::T.line[k][from] & bit(to)); };
  const U64 one = shift(pawns) & empty;
  if constexpr (QUIET_) {
    for (U64 b = one & target & ~last; b;) { const int to = pop(b); if (pin_ok(to - up, to)) out.add(Move(to - up, to, QUIET)); }
    const U64 third = us == WHITE ? att::RANK_1 << 16 : att::RANK_1 << 40;
    for (U64 b = shift(one & third) & empty & target; b;) { const int to = pop(b); if (pin_ok(to - 2 * up, to)) out.add(Move(to - 2 * up, to, DOUBLE_PUSH)); }
    if (!checkers) {
      const int base = us == WHITE ? 0 : 56;
      const int ks = us == WHITE ? WK : BK, qs = us == WHITE ? WQ : BQ;
      if (k == base + 4 && pos.piece_on(base + 4) == make_piece(us, KING)) {
        if ((pos.castling & ks) && pos.piece_on(base + 7) == make_piece(us, ROOK) && !(occ & (bit(base + 5) | bit(base + 6))) &&
            !pos.attacked(base + 5, them) && !pos.attacked(base + 6, them)) out.add(Move(base + 4, base + 6, KING_CASTLE));
        if ((pos.castling & qs) && pos.piece_on(base) == make_piece(us, ROOK) && !(occ & (bit(base + 1) | bit(base + 2) | bit(base + 3))) &&
            !pos.attacked(base + 3, them) && !pos.attacked(base + 2, them)) out.add(Move(base + 4, base + 2, QUEEN_CASTLE));
      }
    }
  }
  if constexpr (TACT) {
    for (U64 b = one & target & last; b;) { const int to = pop(b); if (pin_ok(to - up, to)) add_promos(out, to - up, to, false); }
    for (U64 p = pawns; p;) {
      const int s = pop(p);
      for (U64 c = att::T.pawn[us][s] & enemy & target; c;) {
        const int to = pop(c);
        if (!pin_ok(s, to)) continue;
        if (bit(to) & last) add_promos(out, s, to, true); else out.add(Move(s, to, CAPTURE));
      }
    }
    if (pos.ep != NO_SQ)
      for (U64 p = att::T.pawn[them][pos.ep] & pawns; p;) {
        const Move m(pop(p), pos.ep, EP_CAPTURE);
        if (pos.legal_after(m)) out.add(m);
      }
  }
}
}  // namespace

void generate_legal(Position& pos, MoveList& out, int) { gen<true, true>(pos, out); }
void generate_legal_tactical(Position& pos, MoveList& out, int) { gen<true, false>(pos, out); }
void generate_legal_quiet(Position& pos, MoveList& out) { gen<false, true>(pos, out); }
void generate_tactical_nocheck(const Position& pos, MoveList& out, U64 pinned) { gen<true, false, true>(pos, out, pinned); }
void generate_quiet_nocheck(const Position& pos, MoveList& out, U64 pinned) { gen<false, true, true>(pos, out, pinned); }

bool has_legal_move(Position& pos, int known_check) {
  const Color us = pos.side;
  const int king = pos.king_sq(us);
  const bool check = known_check < 0 ? pos.in_check() : known_check != 0;
  if (!check) {  // a pawn off every line through its king with an empty square ahead can always move
    const U64 lines = att::rook(king, 0) | att::bishop(king, 0);
    const U64 pawns = pos.pieces(us, PAWN) & ~lines;
    if ((us == WHITE ? pawns << 8 : pawns >> 8) & ~pos.occupied()) return true;
  }
  MoveList l;
  gen<true, true>(pos, l);
  return l.n > 0;
}

// Is an arbitrary 16-bit move (from the hash table) a legal move here? Not in check only; in check the caller searches the evasion list.
bool is_legal(const Position& pos, Move m) {
  const Color us = pos.side;
  const int from = m.from(), to = m.to(), fl = m.flags(), p = pos.piece_on(from);
  if (p == NO_PIECE || color_of(p) != us || from == to || fl == 6 || fl == 7) return false;
  const U64 occ = pos.occupied(), t = bit(to);
  const PieceType pt = type_of(p);
  const bool cap = m.is_capture() && fl != EP_CAPTURE;
  if (cap ? !(pos.occupied(~us) & t) || type_of(pos.piece_on(to)) == KING : (occ & t) != 0) return false;
  const int k = pos.king_sq(us);
  if (pt == PAWN) {
    const int up = us == WHITE ? 8 : -8;
    const bool last = to >= 56 || to < 8;
    if (m.is_promo() != last) return false;
    if (fl == EP_CAPTURE) return pos.ep == to && (att::T.pawn[us][from] & t) && pos.legal_after(m);
    if (cap) { if (!(att::T.pawn[us][from] & t)) return false; }
    else if (fl == DOUBLE_PUSH) {
      if (from / 8 != (us == WHITE ? 1 : 6) || to != from + 2 * up || (occ & bit(from + up))) return false;
    } else if (to != from + up || fl == KING_CASTLE || fl == QUEEN_CASTLE) return false;
  } else {
    if (m.is_promo() || fl == EP_CAPTURE || fl == DOUBLE_PUSH) return false;
    if (fl == KING_CASTLE || fl == QUEEN_CASTLE) {
      if (pt != KING) return false;
      Position copy = pos;
      MoveList l;
      gen<false, true>(copy, l);
      for (Move x : l) if (x == m) return true;
      return false;
    }
    U64 a = 0;
    switch (pt) {
      case KNIGHT: a = att::T.knight[from]; break;
      case BISHOP: a = att::bishop(from, occ); break;
      case ROOK: a = att::rook(from, occ); break;
      case QUEEN: a = att::bishop(from, occ) | att::rook(from, occ); break;
      default: a = att::T.king[from]; break;
    }
    if (!(a & t)) return false;
    if (pt == KING) return !(pos.attackers_to(to, occ ^ bit(from)) & pos.occupied(~us) & ~t);
  }
  return !(pos.absolute_pins(us) & bit(from)) || (att::T.line[k][from] & t);
}

std::uint64_t perft(Position& pos, int depth) {
  if (depth == 0) return 1;
  MoveList l;
  generate_legal(pos, l);
  if (depth == 1) return std::uint64_t(l.n);
  std::uint64_t n = 0;
  for (Move m : l) {
    Undo u;
    pos.make(m, u);
    n += perft(pos, depth - 1);
    pos.unmake(m, u);
  }
  return n;
}
Move parse_uci_move(Position& pos, const std::string& s) {
  MoveList l;
  generate_legal(pos, l);
  for (Move m : l)
    if (m.str() == s) return m;
  return Move();
}
}  // namespace bt
