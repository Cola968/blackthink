#include "see.hpp"
#include "eval.hpp"

namespace bt {
namespace {
constexpr int KING_VALUE = 20000;
inline bool on_board(int f, int r) { return f >= 0 && f < 8 && r >= 0 && r < 8; }
inline int value_of(int piece) { return type_of(piece) == KING ? KING_VALUE : PIECE_VALUE[type_of(piece)]; }

U64 slide_attacks(int sq, U64 occ, bool diagonal) {
  static const int D[4][2] = {{1, 1}, {1, -1}, {-1, 1}, {-1, -1}};
  static const int O[4][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}};
  U64 a = 0;
  for (int i = 0; i < 4; ++i) {
    const int* d = diagonal ? D[i] : O[i];
    int f = sq % 8 + d[0], r = sq / 8 + d[1];
    while (on_board(f, r)) {
      int t = r * 8 + f;
      a |= 1ULL << t;
      if (occ >> t & 1) break;
      f += d[0];
      r += d[1];
    }
  }
  return a;
}

U64 step_attacks(int sq, const int (*d)[2], int n) {
  U64 a = 0;
  for (int i = 0; i < n; ++i) {
    int f = sq % 8 + d[i][0], r = sq / 8 + d[i][1];
    if (on_board(f, r)) a |= 1ULL << (r * 8 + f);
  }
  return a;
}

const int KNIGHT_D[8][2] = {{1, 2}, {2, 1}, {-1, 2}, {-2, 1}, {1, -2}, {2, -1}, {-1, -2}, {-2, -1}};
const int KING_D[8][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}};

U64 pieces_of_type(const Position& p, PieceType t) { return p.pieces(WHITE, t) | p.pieces(BLACK, t); }

// All pieces (of both colours) that attack `sq` given occupancy `occ`.
U64 attackers_to(const Position& p, int sq, U64 occ) {
  U64 bq = pieces_of_type(p, BISHOP) | pieces_of_type(p, QUEEN);
  U64 rq = pieces_of_type(p, ROOK) | pieces_of_type(p, QUEEN);
  // A white pawn attacks sq from the squares a black pawn on sq would attack, and vice versa.
  static const int BP[2][2] = {{1, -1}, {-1, -1}}, WP[2][2] = {{1, 1}, {-1, 1}};
  U64 pawns = (step_attacks(sq, BP, 2) & p.pieces(WHITE, PAWN)) | (step_attacks(sq, WP, 2) & p.pieces(BLACK, PAWN));
  return (pawns | (step_attacks(sq, KNIGHT_D, 8) & pieces_of_type(p, KNIGHT)) |
          (step_attacks(sq, KING_D, 8) & pieces_of_type(p, KING)) | (slide_attacks(sq, occ, true) & bq) |
          (slide_attacks(sq, occ, false) & rq)) & occ;
}
}  // namespace

bool see_ge(const Position& pos, Move m, int threshold) {
  if (m.flags() == KING_CASTLE || m.flags() == QUEEN_CASTLE) return 0 >= threshold;
  const int from = m.from(), to = m.to();
  const Color us = color_of(pos.piece_on(from));
  int moving = pos.piece_on(from);
  int captured_sq = to;
  int gain = 0;
  U64 occ = pos.occupied();
  if (m.flags() == EP_CAPTURE) {
    captured_sq = to + (us == WHITE ? -8 : 8);
    gain = PIECE_VALUE[PAWN];
    occ ^= 1ULL << captured_sq;
  } else if (m.is_capture()) {
    gain = value_of(pos.piece_on(to));
  }
  int on_target = value_of(moving);  // value of the piece that stands on `to` and can be recaptured
  if (m.is_promo()) {
    gain += PIECE_VALUE[m.promo_type()] - PIECE_VALUE[PAWN];
    on_target = PIECE_VALUE[m.promo_type()];
  }
  occ ^= 1ULL << from;
  occ |= 1ULL << to;

  // Threshold formulation: `balance` is what the side to move next (the opponent) must still
  // lose/keep for the result to stay >= threshold; walk the capture sequence on `to`.
  int balance = gain - threshold;  // margin we have if the opponent can no longer recapture
  if (balance < 0) return false;
  balance = on_target - balance;   // after the opponent recaptures: what we must win back
  if (balance <= 0) return true;

  U64 attackers = attackers_to(pos, to, occ);
  Color stm = ~us;
  int result = 1;  // 1 = the first mover is currently winning enough
  while (true) {
    attackers &= occ;
    U64 mine = attackers & pos.occupied(stm);
    if (!mine) break;
    // least valuable attacker of the side to move
    int sq = -1;
    PieceType pt = NO_PT;
    for (int t = PAWN; t <= KING && sq < 0; ++t) {
      U64 b = mine & pos.pieces(stm, PieceType(t));
      if (b) { sq = __builtin_ctzll(b); pt = PieceType(t); }
    }
    result ^= 1;
    if (pt == KING) {
      // the king may only capture when the other side has no attacker left
      return (attackers & pos.occupied(~stm)) ? bool(result ^ 1) : bool(result);
    }
    balance = value_of(make_piece(stm, pt)) - balance;
    if (balance < result) break;
    occ ^= 1ULL << sq;  // remove the capturing piece; this can uncover sliders behind it
    attackers |= (slide_attacks(to, occ, true) & (pieces_of_type(pos, BISHOP) | pieces_of_type(pos, QUEEN))) |
                 (slide_attacks(to, occ, false) & (pieces_of_type(pos, ROOK) | pieces_of_type(pos, QUEEN)));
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

