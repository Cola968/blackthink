#include "movegen.hpp"

namespace bt {
namespace {
const int KN[8][2] = {{1, 2}, {2, 1}, {-1, 2}, {-2, 1}, {1, -2}, {2, -1}, {-1, -2}, {-2, -1}};
const int KG[8][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}};
const int DIAG[4][2] = {{1, 1}, {1, -1}, {-1, 1}, {-1, -1}};
const int ORTH[4][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}};
inline bool ok(int f, int r) { return f >= 0 && f < 8 && r >= 0 && r < 8; }

void add_pawn(MoveList& l, int from, int to, bool cap, bool noisy) {
  int r = to / 8;
  if (r == 0 || r == 7)
    for (int i = 3; i >= 0; --i) l.add(Move(from, to, (cap ? PROMO_CAP_N : PROMO_N) + i));
  else if (cap || !noisy)
    l.add(Move(from, to, cap ? CAPTURE : QUIET));
}

// noisy = true: only captures and promotions (same relative order as the full list).
void pseudo(const Position& pos, MoveList& l, bool noisy = false) {
  Color us = pos.side, them = ~us;
  U64 own = pos.occupied(us);
  while (own) {
    const int sq = __builtin_ctzll(own);
    own &= own - 1;
    int p = pos.piece_on(sq);
    int f = sq % 8, r = sq / 8;
    switch (type_of(p)) {
      case PAWN: {
        int dir = us == WHITE ? 1 : -1, start = us == WHITE ? 1 : 6;
        int nr = r + dir;
        if (!ok(f, nr)) break;
        if (pos.piece_on(nr * 8 + f) == NO_PIECE) {
          add_pawn(l, sq, nr * 8 + f, false, noisy);
          if (!noisy && r == start && pos.piece_on((r + 2 * dir) * 8 + f) == NO_PIECE)
            l.add(Move(sq, (r + 2 * dir) * 8 + f, DOUBLE_PUSH));
        }
        for (int df : {-1, 1}) {
          if (!ok(f + df, nr)) continue;
          int t = nr * 8 + f + df, tp = pos.piece_on(t);
          if (tp != NO_PIECE && color_of(tp) == them) add_pawn(l, sq, t, true, noisy);
          else if (t == pos.ep && tp == NO_PIECE) l.add(Move(sq, t, EP_CAPTURE));
        }
        break;
      }
      case KNIGHT:
      case KING: {
        bool kn = type_of(p) == KNIGHT;
        for (int i = 0; i < 8; ++i) {
          const int* d = kn ? KN[i] : KG[i];
          if (!ok(f + d[0], r + d[1])) continue;
          int t = (r + d[1]) * 8 + f + d[0], tp = pos.piece_on(t);
          if (tp == NO_PIECE) { if (!noisy) l.add(Move(sq, t, QUIET)); }
          else if (color_of(tp) == them) l.add(Move(sq, t, CAPTURE));
        }
        break;
      }
      default: {
        PieceType t = type_of(p);
        for (int k = 0; k < 8; ++k) {
          bool diag = k < 4;
          if (diag && t == ROOK) continue;
          if (!diag && t == BISHOP) continue;
          const int* d = diag ? DIAG[k] : ORTH[k - 4];
          int x = f + d[0], y = r + d[1];
          while (ok(x, y)) {
            int to = y * 8 + x, tp = pos.piece_on(to);
            if (tp == NO_PIECE) { if (!noisy) l.add(Move(sq, to, QUIET)); }
            else {
              if (color_of(tp) == them) l.add(Move(sq, to, CAPTURE));
              break;
            }
            x += d[0]; y += d[1];
          }
        }
      }
    }
  }
  if (noisy) return;
  // castling (king must not be in check, pass through or land on attacked squares)
  int base = us == WHITE ? 0 : 56;
  int ks = us == WHITE ? WK : BK, qs = us == WHITE ? WQ : BQ;
  if (pos.piece_on(base + 4) != make_piece(us, KING)) return;
  if ((pos.castling & ks) && pos.piece_on(base + 7) == make_piece(us, ROOK) &&
      pos.piece_on(base + 5) == NO_PIECE && pos.piece_on(base + 6) == NO_PIECE &&
      !pos.attacked(base + 4, them) && !pos.attacked(base + 5, them) && !pos.attacked(base + 6, them))
    l.add(Move(base + 4, base + 6, KING_CASTLE));
  if ((pos.castling & qs) && pos.piece_on(base) == make_piece(us, ROOK) &&
      pos.piece_on(base + 1) == NO_PIECE && pos.piece_on(base + 2) == NO_PIECE &&
      pos.piece_on(base + 3) == NO_PIECE && !pos.attacked(base + 4, them) &&
      !pos.attacked(base + 3, them) && !pos.attacked(base + 2, them))
    l.add(Move(base + 4, base + 2, QUEEN_CASTLE));
}
}  // namespace

void generate_legal(Position& pos, MoveList& out) { generate_moves(pos, out, false); }

// Legal moves; noisy_only = captures and promotions only (quiescence search outside check). Same moves in the same order as the matching subset of generate_legal.
void generate_moves(Position& pos, MoveList& out, bool noisy_only) {
  MoveList ps;
  pseudo(pos, ps, noisy_only);
  Color us = pos.side;
  if (ps.n == 0) return;
  const int king = pos.king_sq(us);
  for (Move m : ps) {
    Undo u;
    pos.make(m, u);
    if (!pos.attacked(m.from() == king ? m.to() : king, ~us)) out.add(m);
    pos.unmake(m, u);
  }
}

void generate_pseudo(const Position& pos, MoveList& out) { pseudo(pos, out, false); }

bool move_is_legal(Position& pos, Move m) {  // pseudo-legal move: does it leave the own king safe? (make/unmake test)
  const Color us = pos.side;
  const int king = pos.king_sq(us);
  Undo u;
  pos.make(m, u);
  const bool legal = !pos.attacked(m.from() == king ? m.to() : king, ~us);
  pos.unmake(m, u);
  return legal;
}

int count_legal_up_to(Position& pos, const MoveList& pseudo_moves, int limit) {  // stops as soon as `limit` legal moves are found
  int n = 0;
  for (Move m : pseudo_moves)
    if (move_is_legal(pos, m) && ++n >= limit) break;
  return n;
}

bool has_legal_move(Position& pos) {
  MoveList ps;
  pseudo(pos, ps);
  const Color us = pos.side;
  const int king = pos.king_sq(us);
  for (Move m : ps) {
    Undo u;
    pos.make(m, u);
    const bool legal = !pos.attacked(m.from() == king ? m.to() : king, ~us);
    pos.unmake(m, u);
    if (legal) return true;
  }
  return false;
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
