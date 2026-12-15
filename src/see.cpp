#include "see.hpp"
#include "eval.hpp"
#include "movegen.hpp"
#include <algorithm>

namespace bt {
namespace {
constexpr int KING_VALUE = 20000;
inline int value_of(int piece) { return type_of(piece) == KING ? KING_VALUE : PIECE_VALUE[type_of(piece)]; }

// Directional rays: first four diagonal, last four orthogonal.
// Removing a single attacker can uncover only its own ray.
struct SeeRays {
  U64 ray[8][64]{};
  int direction[64][64]{};
  constexpr SeeRays() {
    constexpr int df[8] = {1,1,-1,-1,1,-1,0,0};
    constexpr int dr[8] = {1,-1,1,-1,0,0,1,-1};
    for (int sq=0; sq<64; ++sq) {
      for (int t=0;t<64;++t) direction[sq][t]=-1;
      for (int d=0;d<8;++d) {
        for (int f=sq%8+df[d],r=sq/8+dr[d];f>=0&&f<8&&r>=0&&r<8;f+=df[d],r+=dr[d]) {
          const int t=r*8+f;
          ray[d][sq] |= 1ULL<<t;
          direction[sq][t]=d;
        }
      }
    }
  }
};
constexpr SeeRays rays{};
inline U64 ray_attack(int sq, U64 occ, int d) {
  const U64 ray=rays.ray[d][sq];
  const U64 blockers=ray&occ;
  if (!blockers) return ray;
  // Positive square directions: NE, NW, E, N.
  const bool positive = d==0 || d==2 || d==4 || d==6;
  const int first = positive ? __builtin_ctzll(blockers) : 63-__builtin_clzll(blockers);
  return ray & ~rays.ray[d][first];
}
struct SeeLeapers {
  U64 knights[64]{}, kings[64]{}, pawns[2][64]{};
  constexpr SeeLeapers() {
    for (int sq=0; sq<64; ++sq)
      for (int f=0; f<8; ++f)
        for (int r=0; r<8; ++r) {
          const int df=f-sq%8, dr=r-sq/8;
          const int af=df<0?-df:df, ar=dr<0?-dr:dr;
          const U64 b=1ULL<<(8*r+f);
          if (af*ar==2) knights[sq]|=b;
          if (af<=1 && ar<=1 && (af||ar)) kings[sq]|=b;
          if (af==1 && dr==-1) pawns[WHITE][sq]|=b;
          if (af==1 && dr==1) pawns[BLACK][sq]|=b;
        }
  }
};
constexpr SeeLeapers leapers{};
U64 pieces_of_type(const Position& p, PieceType t) { return p.pieces(WHITE, t) | p.pieces(BLACK, t); }

// True if the piece of colour `c` on `from` is absolutely pinned against its king (with the current occupancy `occ`) and a capture on `to`
// would leave the pin line. Exact for the pin geometry; check evasion is not modelled (documented limitation of static exchange).
bool pinned_off_line(const Position& p, Color c, int from, int to, U64 occ) {
  const int k = p.king_sq(c);
  const int d = rays.direction[k][from];
  if (d < 0) return false;
  if ((ray_attack(k, occ, d) & (1ULL << from)) == 0) return false;          // another piece stands between king and `from`
  const U64 enemy = (d < 4 ? (p.pieces(~c, BISHOP) | p.pieces(~c, QUEEN)) : (p.pieces(~c, ROOK) | p.pieces(~c, QUEEN))) & occ;
  if ((ray_attack(k, occ & ~(1ULL << from), d) & enemy) == 0) return false;  // nothing behind it pins
  return rays.direction[k][to] != d;                                          // capture along the pin line stays legal
}

U64 attackers_to(const Position& p, int sq, U64 occ) {
  const U64 bq=(pieces_of_type(p,BISHOP)|pieces_of_type(p,QUEEN))&occ;
  const U64 rq=(pieces_of_type(p,ROOK)|pieces_of_type(p,QUEEN))&occ;
  U64 a=(leapers.pawns[WHITE][sq]&p.pieces(WHITE,PAWN))|
        (leapers.pawns[BLACK][sq]&p.pieces(BLACK,PAWN))|
        (leapers.knights[sq]&pieces_of_type(p,KNIGHT))|
        (leapers.kings[sq]&pieces_of_type(p,KING));
  for (int d=0;d<8;++d) {
    const U64 sliders=d<4?bq:rq;
    if (rays.ray[d][sq]&sliders) a|=ray_attack(sq,occ,d)&sliders;
  }
  return a&occ;
}
// A promotion during an exchange changes both the immediate gain and the
// value of the piece exposed to the next capture. On the rare promotion-rank
// paths use legal same-square captures, with each side free to stop. This
// avoids applying the ordinary swap-threshold early exits to promotion gains.
int capture_gain(const Position& p, Move m) {
  const int victim = m.flags() == EP_CAPTURE ? PIECE_VALUE[PAWN]
                   : m.is_capture() ? value_of(p.piece_on(m.to())) : 0;
  return victim + (m.is_promo() ? PIECE_VALUE[m.promo_type()] - PIECE_VALUE[PAWN] : 0);
}
int promotion_exchange(Position& p, int to) {
  MoveList moves;
  generate_legal_tactical(p, moves);
  int best = 0;
  for (Move m : moves) {
    if (!m.is_capture() || m.to() != to) continue;
    int gain = capture_gain(p, m);
    if (gain <= best) continue;  // the other side can always stop at zero
    Undo u;
    p.make(m, u);
    const int value = gain - promotion_exchange(p, to);
    p.unmake(m, u);
    best = std::max(best, value);
  }
  return best;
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
  const Color promotion_side = to >= 56 ? WHITE : BLACK;
  if ((to < 8 || to >= 56) &&
      (leapers.pawns[promotion_side][to] & pos.pieces(promotion_side, PAWN) & occ)) {
    // The trigger excludes the initial mover and captured en passant pawn.
    Position copy = pos;
    Undo u;
    copy.make(m, u);
    return gain - promotion_exchange(copy, to) >= threshold;
  }
  balance = on_target - balance;
  if (balance <= 0) return true;

  U64 attackers = attackers_to(pos, to, occ);
  Color stm = ~us;
  int result = 1;  // 1 = the first mover is currently winning enough
  while (true) {
    attackers &= occ;
    U64 mine = attackers & pos.occupied(stm);
    if (!mine) break;
    // least valuable attacker of the side to move that may legally capture: an absolutely pinned piece can only capture
    // along its pin line (N6: a pinned recapturer made losing captures look bad, e.g. mating captures were pruned).
    int sq = -1;
    PieceType pt = NO_PT;
    for (int t = PAWN; t <= KING && sq < 0; ++t) {
      U64 b = mine & pos.pieces(stm, PieceType(t));
      while (b) {
        const int cand = __builtin_ctzll(b);
        b &= b - 1;
        if (t != KING && pinned_off_line(pos, stm, cand, to, occ)) continue;
        sq = cand; pt = PieceType(t);
        break;
      }
    }
    if (sq < 0) break;  // every remaining attacker is pinned
    result ^= 1;
    if (pt == KING) {
      // the king may only capture when the other side has no attacker left
      return (attackers & pos.occupied(~stm)) ? bool(result ^ 1) : bool(result);
    }
    balance = value_of(make_piece(stm, pt)) - balance;
    if (balance < result) break;
    occ ^= 1ULL << sq;  // remove the capturing piece; this can uncover sliders behind it
    const int d = rays.direction[to][sq];
    if (d >= 0)
      attackers |= ray_attack(to, occ, d) &
                   (pieces_of_type(pos, d < 4 ? BISHOP : ROOK) | pieces_of_type(pos, QUEEN));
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

