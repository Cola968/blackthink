// V0.2 evaluation: tapered material + piece-square tables.
// The tables are generated from a few hand-written rules below (not copied from other
// engines). Values are untuned first guesses; tuning belongs to later versions.
#include "eval.hpp"
#include <algorithm>
#include <cstdlib>

namespace bt {
namespace {
constexpr int MG_VAL[6] = {100, 310, 330, 480, 950, 0};
constexpr int EG_VAL[6] = {120, 290, 320, 520, 980, 0};
constexpr int PHASE_W[6] = {0, 1, 1, 2, 4, 0};
constexpr int PHASE_MAX = 24;

struct Tables {
  int mg[6][64], eg[6][64];  // from White's point of view, index = rank*8+file
  Tables() {
    for (int sq = 0; sq < 64; ++sq) {
      int f = sq % 8, r = sq / 8;
      // distance from the four centre squares: 0 (centre) .. 3 (rim)
      int cf = std::max(3 - f, f - 4), cr = std::max(3 - r, r - 4);
      int centre = cf + cr;           // 0..6
      int rim = std::max(cf, cr);     // 0..3
      // pawns: advance in the endgame, occupy the centre in the middlegame
      bool central_file = f == 3 || f == 4;
      if (r == 0 || r == 7) mg[PAWN][sq] = 0;
      else if (central_file) mg[PAWN][sq] = r == 1 ? -10 : (r - 1) * 8;  // nudge d/e pawns forward
      else mg[PAWN][sq] = (r - 1) * 3;
      eg[PAWN][sq] = (r == 0 || r == 7) ? 0 : (r - 1) * 12;
      mg[KNIGHT][sq] = 20 - 8 * centre - (rim == 3 ? 10 : 0);
      eg[KNIGHT][sq] = 15 - 6 * centre;
      mg[BISHOP][sq] = 10 - 4 * centre - (rim == 3 ? 5 : 0);
      eg[BISHOP][sq] = 8 - 3 * centre;
      mg[ROOK][sq] = (r == 6 ? 20 : 0) + ((f == 3 || f == 4) ? 5 : 0);
      eg[ROOK][sq] = r == 6 ? 15 : 0;
      mg[QUEEN][sq] = 5 - 2 * centre;
      eg[QUEEN][sq] = 10 - 4 * centre;
      // king: stay home and on the wing in the middlegame, centralise in the endgame
      mg[KING][sq] = -25 * r + (f <= 2 || f >= 6 ? 15 : -10) - (r >= 2 ? 20 : 0);
      eg[KING][sq] = 20 - 10 * centre;
    }
  }
};
const Tables T;
}  // namespace

int evaluate(const Position& pos) {
  int mg[2] = {0, 0}, eg[2] = {0, 0}, phase = 0;
  for (Color c : {WHITE, BLACK}) {
    for (int t = PAWN; t <= KING; ++t) {
      U64 b = pos.pieces(c, PieceType(t));
      while (b) {
        int sq = __builtin_ctzll(b);
        b &= b - 1;
        int s = c == WHITE ? sq : sq ^ 56;  // mirror for Black
        mg[c] += MG_VAL[t] + T.mg[t][s];
        eg[c] += EG_VAL[t] + T.eg[t][s];
        phase += PHASE_W[t];
      }
    }
    if (__builtin_popcountll(pos.pieces(c, BISHOP)) >= 2) { mg[c] += 30; eg[c] += 40; }
  }
  phase = std::min(phase, PHASE_MAX);
  int mgs = mg[WHITE] - mg[BLACK], egs = eg[WHITE] - eg[BLACK];
  int score = (mgs * phase + egs * (PHASE_MAX - phase)) / PHASE_MAX;
  return pos.side == WHITE ? score : -score;
}
}  // namespace bt

