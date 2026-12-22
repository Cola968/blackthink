#pragma once
#include <array>
#include <cstdint>
#include "position.hpp"

namespace bt::research {
constexpr int PAWN_SAME_RELATIONS = 120;   // (signed file delta, forward-rank delta)
constexpr int PAWN_CROSS_RELATIONS = 225;  // (signed file delta, signed rank delta)
constexpr int PAWN_TAGS = 40;              // five structural tags x eight relative ranks
constexpr int PAWN_PAIR_FEATURES = PAWN_SAME_RELATIONS + PAWN_CROSS_RELATIONS + PAWN_TAGS;
// Lossless domain compression for legal positions (pawns on relative ranks 1..6).
constexpr int PAWN_PAIR_FEATURES_COMPACT = 277;
enum PawnStructureTag : int { PAWN_ISOLATED = 0, PAWN_DOUBLED = 1, PAWN_CHAINED = 2, PAWN_PASSED = 3, PAWN_BLOCKED = 4 };
constexpr int PAWN_TAG_BASE = PAWN_SAME_RELATIONS + PAWN_CROSS_RELATIONS;
constexpr int pawn_tag_feature(PawnStructureTag tag, int relative_rank) {
  return PAWN_TAG_BASE + int(tag) * 8 + relative_rank;
}
using PawnPairCounts = std::array<std::array<std::int16_t, PAWN_PAIR_FEATURES>, 2>;
using CompactPawnPairCounts = std::array<std::array<std::int16_t, PAWN_PAIR_FEATURES_COMPACT>, 2>;
enum class PawnPairEncoding { Count, Binary, Saturated2 };
enum class PawnTransitionKind : int { PawnMove, Capture, Promotion, EnPassant, NonPawnMove, NullMove, MirrorChange, Other, Count };
struct PawnDeltaStats {
  std::uint64_t transitions = 0;
  std::uint64_t changed_bins = 0;
  std::uint16_t max_changed_bins = 0;
  double average_changed_bins() const { return transitions ? double(changed_bins) / double(transitions) : 0.0; }
};
using PawnDeltaStatsByKind = std::array<PawnDeltaStats, static_cast<int>(PawnTransitionKind::Count)>;
struct CompactPawnFeatureDelta {
  std::uint8_t perspective = 0;
  std::uint16_t bin = 0;
  std::int16_t count_delta = 0;
};
struct CompactPawnDelta {
  std::array<CompactPawnFeatureDelta, 2 * PAWN_PAIR_FEATURES_COMPACT> entries{};
  std::uint16_t size = 0;
  bool valid = true;
};

// Research-only A3-oriented pair extractor; does not alter the production BTNN format.
PawnPairCounts extract_pawn_pair_features(const Position& pos);
PawnPairCounts encode_pawn_pair_features(const PawnPairCounts& raw, PawnPairEncoding encoding);
// Returns false if a nominally unreachable bin is nonzero (useful for finding illegal-input assumptions).
bool compact_pawn_pair_features(const PawnPairCounts& full, CompactPawnPairCounts& compact);
PawnPairCounts expand_compact_pawn_pair_features(const CompactPawnPairCounts& compact);
// Reference delta coalesces repeated relation events to at most one signed update per perspective/bin.
CompactPawnDelta build_compact_pawn_delta(const Position& before, const Position& after, PawnPairEncoding encoding);
// Diagnostic-only helper: performs independent full extractions; it is not intended for a search hot path.
PawnTransitionKind classify_pawn_transition(const Position& before, const Position& after, Move move);
void record_pawn_feature_delta(const Position& before, const Position& after, PawnTransitionKind kind,
                               PawnPairEncoding encoding, PawnDeltaStatsByKind& stats);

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
