#include "movegen.hpp"

namespace bt {
namespace {
const int KN[8][2] = {{1, 2}, {2, 1}, {-1, 2}, {-2, 1}, {1, -2}, {2, -1}, {-1, -2}, {-2, -1}};
const int KG[8][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}};
const int DIAG[4][2] = {{1, 1}, {1, -1}, {-1, 1}, {-1, -1}};
const int ORTH[4][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}};
inline bool ok(int f, int r) { return f >= 0 && f < 8 && r >= 0 && r < 8; }

// Precompute ordered leaper destinations and directional masks. Direction
// ordering remains identical to the mailbox generator (including tie breaks).
struct MoveGeometry {
  int knight[64][8]{}, king[64][8]{};
  U64 ray[64][8]{}, line[64]{};
  constexpr MoveGeometry() {
    constexpr int kn[8][2]={{1,2},{2,1},{-1,2},{-2,1},{1,-2},{2,-1},{-1,-2},{-2,-1}};
    constexpr int kg[8][2]={{1,0},{-1,0},{0,1},{0,-1},{1,1},{1,-1},{-1,1},{-1,-1}};
    constexpr int dirs[8][2]={{1,1},{1,-1},{-1,1},{-1,-1},{1,0},{-1,0},{0,1},{0,-1}};
    for(int q=0;q<64;++q) {
      for(int i=0;i<8;++i) {
        const int x=q%8, y=q/8;
        auto target=[&](const int* d) { int f=x+d[0],r=y+d[1]; return f>=0&&f<8&&r>=0&&r<8 ? r*8+f : -1; };
        knight[q][i]=target(kn[i]); king[q][i]=target(kg[i]);
        int f=x+dirs[i][0],r=y+dirs[i][1];
        while(f>=0&&f<8&&r>=0&&r<8) {ray[q][i]|=U64(1)<<(r*8+f);line[q]|=U64(1)<<(r*8+f);f+=dirs[i][0];r+=dirs[i][1];}
      }
    }
  }
};
constexpr MoveGeometry GEO{};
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
  const U64 enemy = pos.occupied(them), occupied = pos.occupied();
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
        const int* targets = type_of(p) == KNIGHT ? GEO.knight[sq] : GEO.king[sq];
        for (int i = 0; i < 8; ++i) {
          const int t = targets[i];
          if (t < 0) continue;
          const U64 bit = U64(1) << t;
          if (enemy & bit) {
            if (add(Move(sq, t, CAPTURE))) return true;
          } else if constexpr (!Tactical) {
            if (!(occupied & bit) && add(Move(sq, t, QUIET))) return true;
          }
        }
        break;
      }
      default: {
        const PieceType t = type_of(p);
        for (int k = 0; k < 8; ++k) {
          const bool diag = k < 4;
          if (diag && t == ROOK) continue;
          if (!diag && t == BISHOP) continue;
          const U64 ray = GEO.ray[sq][k];
          if constexpr (Tactical) {
            if (!(ray & enemy)) continue;
          }
          const U64 blockers = ray & occupied;
          const bool ascending = k == 0 || k == 2 || k == 4 || k == 6;
          int first = blockers ? (ascending ? __builtin_ctzll(blockers) : 63 - __builtin_clzll(blockers)) : -1;
          if constexpr (!Tactical) {
            U64 quiet = ray;
            if (first >= 0) {
              U64 bit = U64(1) << first;
              quiet &= ascending ? bit - 1 : ~(bit | (bit - 1));
            }
            while (quiet) {
              int to = ascending ? __builtin_ctzll(quiet) : 63 - __builtin_clzll(quiet);
              if (add(Move(sq, to, QUIET))) return true;
              quiet ^= U64(1) << to;
            }
          }
          if (first >= 0 && (enemy & (U64(1) << first)) && add(Move(sq, first, CAPTURE))) return true;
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
#if defined(BT_EVASION_PREFILTER) && BT_EVASION_PREFILTER
  const U64 evasion_targets;
#endif
  explicit LegalFilter(Position& p, int known_check = -1)
      : pos(p), us(p.side), king(p.king_sq(us)), in_check(known_check < 0 ? p.attacked(king, ~us) : known_check != 0),
        pinned(in_check ? 0 : p.absolute_pins(us))
#if defined(BT_EVASION_PREFILTER) && BT_EVASION_PREFILTER
        , evasion_targets(in_check ? p.nonking_evasion_targets(us) : ~U64(0))
#endif
        {}
  bool operator()(Move m) {
#if defined(BT_EVASION_PREFILTER) && BT_EVASION_PREFILTER
    // EP can remove a checker from a square other than the destination.
    // King evasions change the checked square. Both keep full validation.
    if (in_check && m.from() != king && m.flags() != EP_CAPTURE &&
        !(evasion_targets & (U64(1) << m.to()))) return false;
#endif
    if (!in_check && m.from() != king && m.flags() != EP_CAPTURE &&
        !(pinned & (U64(1) << m.from()))) return true;
    return pos.legal_after(m);
  }
};
}  // namespace

void generate_legal(Position& pos, MoveList& out, int known_check) {
  LegalFilter legal(pos, known_check);
  pseudo<false>(pos, [&](Move m) { if (legal(m)) out.add(m); return false; });
}
void generate_legal_tactical(Position& pos, MoveList& out, int known_check) {
  LegalFilter legal(pos, known_check);
  pseudo<true>(pos, [&](Move m) { if (legal(m)) out.add(m); return false; });
}
bool has_legal_move(Position& pos, int known_check) {
  const Color us = pos.side;
  const int king = pos.king_sq(us);
  const bool check = known_check < 0 ? pos.attacked(king, ~us) : known_check != 0;
  // A pawn off every ray through its king cannot expose a slider check by
  // advancing. A single empty destination proves non-stalemate without pins.
  // Exclude the last rank (invalid for a pawn, but keep the test explicit).
  if (!check) {
    const U64 pawns = pos.pieces(us, PAWN) & ~GEO.line[king];
    const U64 pushes = us == WHITE ? pawns << 8 : pawns >> 8;
    if (pushes & ~pos.occupied()) return true;
  }
  LegalFilter legal(pos, check);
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

