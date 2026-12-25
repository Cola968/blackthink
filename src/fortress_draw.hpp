#pragma once
#include <bit>
#include <cstdlib>
#include "position.hpp"
namespace bt::research {
// Sound minimax draw, not a FIDE dead-position claim. Caller supplies a legal
// position; conservative castling/EP guard for this isolated prototype.
// Does not prescribe moves at a root or a restricted/singular search node.
inline bool wrong_bishop_rook_pawn_draw(const Position& p, bool enabled=false) {
  if (!enabled || std::popcount(p.occupied()) != 4 || p.castling || p.ep != NO_SQ) return false;
  for (Color strong : {WHITE, BLACK}) {
    const U64 pawns = p.pieces(strong,PAWN), bishops = p.pieces(strong,BISHOP);
    if (!std::has_single_bit(pawns) || !std::has_single_bit(bishops) ||
        !std::has_single_bit(p.pieces(strong,KING)) ||
        !std::has_single_bit(p.pieces(~strong,KING))) continue;
    const int pawn = std::countr_zero(pawns), bishop = std::countr_zero(bishops);
    const int f = pawn & 7, r = pawn >> 3;
    if ((f != 0 && f != 7) || r == 0 || r == 7) return false;
    const int corner_rank = strong == WHITE ? 7 : 0;
    if ((((bishop & 7) + (bishop >> 3)) & 1) == ((f + corner_rank) & 1)) return false;
    const int defender = p.king_sq(~strong);
    return std::abs((defender & 7) - f) <= 1 && std::abs((defender >> 3) - corner_rank) <= 1;
  }
  return false;
}
} // namespace bt::research
namespace bt::research {
// Only active ancestors matter: current and earlier plies are on the search stack.
// A null or singular-excluded ancestor makes the path counterfactual. Future
// stack slots may be stale and must not suppress a real path.
inline bool fortress_path_allows(int ply, bool restricted_root, bool mate_limited,
                                 bool excluded_line, const bool* after_null,
                                 const Move* excluded) {
  if (ply <= 0 || restricted_root || mate_limited || excluded_line) return false;
  for (int p = 0; p <= ply; ++p)
    if (after_null[p] || !(excluded[p] == Move())) return false;
  return true;
}
}
