#pragma once
#include <array>
#include <cstdint>
#include "position.hpp"

namespace bt::research {
constexpr int PAWN_SAME_RELATIONS = 120;   // (signed file delta, forward-rank delta)
constexpr int PAWN_CROSS_RELATIONS = 225;  // (signed file delta, signed rank delta)
constexpr int PAWN_TAGS = 40;              // five structural tags x eight relative ranks
constexpr int PAWN_PAIR_FEATURES = PAWN_SAME_RELATIONS + PAWN_CROSS_RELATIONS + PAWN_TAGS;
using PawnPairCounts = std::array<std::array<std::int16_t, PAWN_PAIR_FEATURES>, 2>;

// Research-only A3-oriented pair extractor; does not alter the production BTNN format.
PawnPairCounts extract_pawn_pair_features(const Position& pos);

class PawnPairAccumulator {
 public:
  void reset(const Position& pos);
  // Incremental transition from the stored position to after; apply either the made
  // position or the undone position to cover make/unmake and null-move sequences.
  void apply(const Position& after);
  const PawnPairCounts& counts() const { return counts_; }
  bool initialized() const { return initialized_; }
 private:
  Position position_;
  PawnPairCounts counts_{};
  bool initialized_ = false;
};
}  // namespace bt::research
