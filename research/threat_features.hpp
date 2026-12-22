#pragma once
#include <array>
#include <cstdint>
#include "position.hpp"

namespace bt::research {
constexpr int THREAT_VICTIM_TYPES = 6;
constexpr int THREAT_STATE_KINDS = 8;
constexpr int THREAT_VICTIM_STATE_FEATURES = THREAT_VICTIM_TYPES * THREAT_STATE_KINDS;
constexpr int THREAT_RELATION_FEATURES = 2 * 6 * 6;  // attacker side relative to POV x attacker type x victim type

enum ThreatVictimState : int {
  ThreatAttackedEnemy = 0, ThreatEnemyDefended = 1, ThreatEnemyLoose = 2, ThreatEnemyMultiAttacked = 3,
  ThreatEnemyXray = 4, ThreatEnemyPinnedAttacker = 5, ThreatOwnUnderAttack = 6, ThreatOwnLoose = 7
};
enum ThreatSquareFlag : std::uint16_t {
  ThreatWhiteGeometric = 1 << 0, ThreatBlackGeometric = 1 << 1,
  ThreatWhiteMultiple = 1 << 2, ThreatBlackMultiple = 1 << 3,
  ThreatWhiteXray = 1 << 4, ThreatBlackXray = 1 << 5,
  ThreatWhitePinnedAttacker = 1 << 6, ThreatBlackPinnedAttacker = 1 << 7
};
struct ThreatReference {
  // For each POV: victim-type x state bins, plus relative-attacker-side/type/victim-type histograms.
  std::array<std::array<std::uint16_t, THREAT_VICTIM_STATE_FEATURES>, 2> victim_state{};
  std::array<std::array<std::uint16_t, THREAT_RELATION_FEATURES>, 2> relations{};
  // Exact per-square geometric/xray/pinned-attacker diagnostics; no legality is implied.
  std::array<std::uint16_t, 64> square_flags{};
  // Actual legal capture targets for the current side to move only; EP marks the captured pawn square.
  std::array<U64, 2> legal_capture_victims{};
  // Number of geometrically attacked squares in each perspective king's adjacent ring.
  std::array<std::uint8_t, 2> enemy_attacked_king_ring{};
};

// Geometric attacks use the occupied board and include pinned pieces. X-ray means a compatible
// slider lies exactly one occupied blocker behind the target on a ray. Legal capture targets are
// separately generated for the current side to move and never inferred from geometric attack.
ThreatReference extract_threat_reference(Position pos);
}  // namespace bt::research
