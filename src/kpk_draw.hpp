#pragma once
#include <bit>
#include <cstdint>
#include "position.hpp"

namespace bt::detail {
// RESEARCH_ONLY. Exact *draw* recognizer using our independent KPK reachability
// table. A draw in the unlimited-move game remains a draw with an earlier rule-50
// claim; no oracle win, DTZ, mate score or root move is inferred.
// No new foreign code or data. Reject unsupported board states conservatively.
inline bool kpk_theoretical_draw(const Position& pos) {
  if (std::popcount(pos.occupied()) != 3 || pos.castling || pos.ep != NO_SQ) return false;
  const U64 wp = pos.pieces(WHITE, PAWN), bp = pos.pieces(BLACK, PAWN);
  if (std::popcount(wp | bp) != 1 || std::popcount(pos.pieces(WHITE,KING))!=1 ||
      std::popcount(pos.pieces(BLACK,KING))!=1) return false;
  const Color owner = wp ? WHITE : BLACK;
  const int flip = owner == WHITE ? 0 : 56;
  const int p = static_cast<int>(std::countr_zero(wp | bp)) ^ flip;
  if (p < 8 || p >= 56) return false;
  const int w = pos.king_sq(owner) ^ flip, b = pos.king_sq(~owner) ^ flip;
  const unsigned side = pos.side != owner;
  const unsigned idx = (((side * 64 + w) * 64 + b) * 48 + p - 8);
  static constexpr std::uint8_t draws[] = {
#include "kpk_draw_bits.inc"
  };
  static_assert(sizeof(draws)==2*64*64*48/8);
  return ((draws[idx / 8] >> (idx % 8)) & 1) != 0;
}
}  // namespace bt::detail
