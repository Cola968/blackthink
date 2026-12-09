#include "movegen.hpp"

namespace bt {
namespace {
const int KN[8][2] = {{1, 2}, {2, 1}, {-1, 2}, {-2, 1}, {1, -2}, {2, -1}, {-1, -2}, {-2, -1}};
const int KG[8][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}};
const int DIAG[4][2] = {{1, 1}, {1, -1}, {-1, 1}, {-1, -1}};
const int ORTH[4][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}};
inline bool ok(int f, int r) { return f >= 0 && f < 8 && r >= 0 && r < 8; }

// A visitor returns true to stop generation; false continues in the original order.
template <class Add>
bool add_pawn(Add& add, int from, int to, bool cap) {
  const int r = to / 8;
  if (r == 0 || r == 7) {
    for (int i = 3; i >= 0; --i)
      if (add(Move(from, to, (cap ? PROMO_CAP_N : PROMO_N) + i))) return true;
    return false;
  }
  return add(Move(from, to, cap ? CAPTURE : QUIET));
}

template <bool Tactical, class Add>
bool pseudo(const Position& pos, Add&& add) {
  const Color us = pos.side, them = ~us;
  const U64 enemy = pos.occupied(them);
  for (U64 own = pos.occupied(us); own; own &= own - 1) {
    const int sq = __builtin_ctzll(own);
    const int p = pos.piece_on(sq);
    const int f = sq % 8, r = sq / 8;
    switch (type_of(p)) {
      case PAWN: {
        const int dir = us == WHITE ? 1 : -1, start = us == WHITE ? 1 : 6;
        const int nr = r + dir;
        if (!ok(f, nr)) break;
        if ((!Tactical || nr == 0 || nr == 7) && pos.piece_on(nr * 8 + f) == NO_PIECE) {
          if (add_pawn(add, sq, nr * 8 + f, false)) return true;
          if (!Tactical && r == start && pos.piece_on((r + 2 * dir) * 8 + f) == NO_PIECE &&
              add(Move(sq, (r + 2 * dir) * 8 + f, DOUBLE_PUSH))) return true;
        }
        for (int df : {-1, 1}) {
          if (!ok(f + df, nr)) continue;
          const int t = nr * 8 + f + df, tp = pos.piece_on(t);
          if (tp != NO_PIECE && color_of(tp) == them) {
            if (add_pawn(add, sq, t, true)) return true;
          } else if (t == pos.ep && tp == NO_PIECE && add(Move(sq, t, EP_CAPTURE))) return true;
        }
        break;
      }
      case KNIGHT:
      case KING: {
        const bool kn = type_of(p) == KNIGHT;
        for (int i = 0; i < 8; ++i) {
          const int* d = kn ? KN[i] : KG[i];
          if (!ok(f + d[0], r + d[1])) continue;
          const int t = (r + d[1]) * 8 + f + d[0], tp = pos.piece_on(t);
          if (tp == NO_PIECE) {
            if (!Tactical && add(Move(sq, t, QUIET))) return true;
          } else if ((enemy & (U64(1) << t)) && add(Move(sq, t, CAPTURE))) return true;
        }
        break;
      }
      default: {
        const PieceType t = type_of(p);
        for (int k = 0; k < 8; ++k) {
          const bool diag = k < 4;
          if (diag && t == ROOK) continue;
          if (!diag && t == BISHOP) continue;
          const int* d = diag ? DIAG[k] : ORTH[k - 4];
          int x = f + d[0], y = r + d[1];
          while (ok(x, y)) {
            const int to = y * 8 + x, tp = pos.piece_on(to);
            if (tp == NO_PIECE) {
              if (!Tactical && add(Move(sq, to, QUIET))) return true;
            } else {
              if ((enemy & (U64(1) << to)) && add(Move(sq, to, CAPTURE))) return true;
              break;
            }
            x += d[0]; y += d[1];
          }
        }
      }
    }
  }
  if constexpr (!Tactical) {
    const int base = us == WHITE ? 0 : 56;
    const int ks = us == WHITE ? WK : BK, qs = us == WHITE ? WQ : BQ;
    if (pos.piece_on(base + 4) != make_piece(us, KING)) return false;
    if ((pos.castling & ks) && pos.piece_on(base + 7) == make_piece(us, ROOK) &&
        pos.piece_on(base + 5) == NO_PIECE && pos.piece_on(base + 6) == NO_PIECE &&
        !pos.attacked(base + 4, them) && !pos.attacked(base + 5, them) && !pos.attacked(base + 6, them) &&
        add(Move(base + 4, base + 6, KING_CASTLE))) return true;
    if ((pos.castling & qs) && pos.piece_on(base) == make_piece(us, ROOK) &&
        pos.piece_on(base + 1) == NO_PIECE && pos.piece_on(base + 2) == NO_PIECE &&
        pos.piece_on(base + 3) == NO_PIECE && !pos.attacked(base + 4, them) &&
        !pos.attacked(base + 3, them) && !pos.attacked(base + 2, them) &&
        add(Move(base + 4, base + 2, QUEEN_CASTLE))) return true;
  }
  return false;
}

struct LegalFilter {
  Position& pos;
  const Color us;
  const int king;
  const bool in_check;
  const U64 pinned;
  explicit LegalFilter(Position& p)
      : pos(p), us(p.side), king(p.king_sq(us)), in_check(p.attacked(king, ~us)),
        pinned(in_check ? 0 : p.absolute_pins(us)) {}
  bool operator()(Move m) {
    if (!in_check && m.from() != king && m.flags() != EP_CAPTURE &&
        !(pinned & (U64(1) << m.from()))) return true;
    Undo u;
    pos.make(m, u);
    const bool legal = !pos.attacked(m.from() == king ? m.to() : king, ~us);
    pos.unmake(m, u);
    return legal;
  }
};
}  // namespace

void generate_legal(Position& pos, MoveList& out) {
  LegalFilter legal(pos);
  pseudo<false>(pos, [&](Move m) { if (legal(m)) out.add(m); return false; });
}
void generate_legal_tactical(Position& pos, MoveList& out) {
  LegalFilter legal(pos);
  pseudo<true>(pos, [&](Move m) { if (legal(m)) out.add(m); return false; });
}
bool has_legal_move(Position& pos) {
  LegalFilter legal(pos);
  return pseudo<false>(pos, [&](Move m) { return legal(m); });
}

std::uint64_t perft(Position& pos, int depth) {
  if (depth == 0) return 1;
  MoveList l;
  generate_legal(pos, l);
  if (depth == 1) return l.n;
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

