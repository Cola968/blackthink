#include "see.hpp"
#include "attacks.hpp"
#include "eval.hpp"

namespace bt {
namespace {
constexpr int KING_VALUE = 20000;
inline int value_of(int piece) { return type_of(piece) == KING ? KING_VALUE : PIECE_VALUE[type_of(piece)]; }
}  // namespace

// Static exchange on the target square: true if the move wins at least `threshold`. Absolutely pinned pieces only capture along their pin line;
// a pawn that recaptures on its last rank promotes to a queen.
bool see_ge(const Position& pos, Move m, int threshold) {
  using att::bit;
  if (m.flags() == KING_CASTLE || m.flags() == QUEEN_CASTLE) return 0 >= threshold;
  const int from = m.from(), to = m.to();
  const Color us = color_of(pos.piece_on(from));
  int gain = 0;
  U64 occ = pos.occupied();
  if (m.flags() == EP_CAPTURE) {
    gain = PIECE_VALUE[PAWN];
    occ ^= bit(to + (us == WHITE ? -8 : 8));
  } else if (m.is_capture()) {
    gain = value_of(pos.piece_on(to));
  }
  int on_target = value_of(pos.piece_on(from));  // value of the piece that stands on `to` and can be recaptured
  if (m.is_promo()) {
    gain += PIECE_VALUE[m.promo_type()] - PIECE_VALUE[PAWN];
    on_target = PIECE_VALUE[m.promo_type()];
  }
  occ = (occ ^ bit(from)) | bit(to);

  int balance = gain - threshold;  // margin if the opponent can no longer recapture
  if (balance < 0) return false;
  balance = on_target - balance;  // what must be won back after the recapture
  const bool last = to < 8 || to >= 56;
  if (balance <= 0 && !last) return true;
  const bool opp_promotes = last && (us == WHITE ? to < 8 : to >= 56) && (att::T.pawn[us][to] & pos.pieces(~us, PAWN) & occ);
  if (balance <= 0 && !opp_promotes) return true;

  const U64 queens = pos.pieces(WHITE, QUEEN) | pos.pieces(BLACK, QUEEN);
  const U64 diag = pos.pieces(WHITE, BISHOP) | pos.pieces(BLACK, BISHOP) | queens, orth = pos.pieces(WHITE, ROOK) | pos.pieces(BLACK, ROOK) | queens;
  U64 attackers = pos.attackers_to(to, occ);
  U64 pinned[2] = {0, 0};
  bool have_pins[2] = {false, false};
  Color stm = ~us;
  int result = 1;  // 1: the first mover is currently winning enough
  while (true) {
    attackers &= occ;
    U64 mine = attackers & pos.occupied(stm);
    if (!mine) break;
    if (!have_pins[stm]) {
      have_pins[stm] = true;
      // only pieces still pinned with the pinner on the board count; a pinner is not removed unless it takes part in the exchange
      for (U64 p = pos.absolute_pins(stm); p; p &= p - 1) {
        const int s = __builtin_ctzll(p);
        if (!(att::T.line[pos.king_sq(stm)][s] & bit(to))) pinned[stm] |= bit(s);
      }
    }
    if (pinned[stm] & mine) {
      const int k = pos.king_sq(stm);
      for (U64 p = pinned[stm] & mine; p; p &= p - 1) {
        const int s = __builtin_ctzll(p);
        const U64 line = att::T.line[k][s], o = occ ^ bit(s), theirs = pos.occupied(~stm) & o;
        const bool still = ((att::bishop(k, o) & diag & theirs) | (att::rook(k, o) & orth & theirs)) & line;
        if (still) mine ^= bit(s);
      }
      if (!mine) break;
    }
    int t = PAWN;
    U64 b = 0;
    for (; t <= KING; ++t)
      if ((b = mine & pos.pieces(stm, PieceType(t)))) break;
    result ^= 1;
    if (t == KING) return (attackers & pos.occupied(~stm)) ? bool(result ^ 1) : bool(result);  // the king cannot capture a protected piece
    const bool promotes = t == PAWN && (stm == WHITE ? to >= 56 : to < 8);
    balance = (promotes ? PIECE_VALUE[PAWN] : PIECE_VALUE[t]) - balance;
    if (balance < result) break;
    occ ^= b & (0 - b);
    if (t == PAWN || t == BISHOP || t == QUEEN) attackers |= att::bishop(to, occ) & diag;
    if (t == ROOK || t == QUEEN) attackers |= att::rook(to, occ) & orth;
    stm = ~stm;
  }
  return bool(result);
}

int see_value(const Position& pos, Move m) {
  int lo = -KING_VALUE, hi = KING_VALUE;  // largest threshold with see_ge true
  while (lo < hi) {
    int mid = lo + (hi - lo + 1) / 2;
    if (see_ge(pos, m, mid)) lo = mid; else hi = mid - 1;
  }
  return lo;
}
}  // namespace bt
