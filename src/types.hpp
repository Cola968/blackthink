#pragma once
#include <cstdint>
#include <string>

namespace bt {
using U64 = std::uint64_t;
enum Color : int { WHITE, BLACK };
enum PieceType : int { PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING, NO_PT };
// piece = color*6 + type; 12 = empty
constexpr int NO_PIECE = 12;
constexpr int NO_SQ = 64;
constexpr int make_piece(Color c, PieceType t) { return c * 6 + t; }
constexpr Color color_of(int p) { return Color(p / 6); }
constexpr PieceType type_of(int p) { return PieceType(p % 6); }
constexpr Color operator~(Color c) { return Color(c ^ 1); }

enum CastleRight : int { WK = 1, WQ = 2, BK = 4, BQ = 8 };

// Move: from(6) | to(6)<<6 | flags(4)<<12
enum MoveFlag : int {
  QUIET = 0, DOUBLE_PUSH = 1, KING_CASTLE = 2, QUEEN_CASTLE = 3, CAPTURE = 4, EP_CAPTURE = 5,
  PROMO_N = 8, PROMO_B = 9, PROMO_R = 10, PROMO_Q = 11,
  PROMO_CAP_N = 12, PROMO_CAP_B = 13, PROMO_CAP_R = 14, PROMO_CAP_Q = 15
};
struct Move {
  std::uint16_t v = 0;
  constexpr Move() = default;
  constexpr Move(int from, int to, int flags) : v(std::uint16_t(from | (to << 6) | (flags << 12))) {}
  constexpr int from() const { return v & 63; }
  constexpr int to() const { return (v >> 6) & 63; }
  constexpr int flags() const { return v >> 12; }
  constexpr bool is_promo() const { return flags() >= 8; }
  constexpr bool is_capture() const { return (flags() & 4) != 0; }
  constexpr PieceType promo_type() const { return PieceType(KNIGHT + (flags() & 3)); }
  constexpr bool operator==(Move o) const { return v == o.v; }
  std::string str() const;
};
}  // namespace bt

