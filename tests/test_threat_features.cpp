#include "threat_features.hpp"
#include <cstdio>
#include "position.hpp"

using namespace bt;
using namespace bt::research;
static int failures = 0;
static void check(bool ok, const char* message) {
  if (!ok) { ++failures; std::printf("FAIL: %s\n", message); }
}
static int victim(const ThreatReference& t, Color pov, PieceType pt, ThreatVictimState state) {
  return t.victim_state[pov][int(pt) * THREAT_STATE_KINDS + int(state)];
}
static bool geometric_map_matches(const Position& p, const ThreatReference& t) {
  for (int sq = 0; sq < 64; ++sq)
    for (int side = 0; side < 2; ++side) {
      const auto bit = side == WHITE ? ThreatWhiteGeometric : ThreatBlackGeometric;
      if (bool(t.square_flags[sq] & bit) != p.attacked(sq, Color(side))) return false;
    }
  return true;
}
int main() {
  Position p;
  check(p.set_fen("7k/q7/8/8/8/8/8/R3K3 w - - 0 1"), "direct legal capture FEN accepted");
  ThreatReference t = extract_threat_reference(p);
  check(geometric_map_matches(p, t), "field map matches independent Position::attacked on all squares");
  const int a7 = 48;
  check(t.square_flags[a7] & ThreatWhiteGeometric, "rook geometric attack reaches queen on a7");
  check(t.legal_capture_victims[WHITE] & (U64(1) << a7), "legal capture mask contains capturable queen");
  check(victim(t, WHITE, QUEEN, ThreatAttackedEnemy) == 1, "victim-state counts attacked queen");

  check(p.set_fen("4r2k/8/8/8/8/8/q3R3/4K3 w - - 0 1"), "pinned geometric attacker FEN accepted");
  t = extract_threat_reference(p);
  check(geometric_map_matches(p, t), "pinned-position geometric map matches Position::attacked");
  const int a2 = 8, e2 = 12;
  check((p.absolute_pins(WHITE) & (U64(1) << e2)) != 0, "test rook is absolutely pinned");
  check(t.square_flags[a2] & ThreatWhiteGeometric, "pinned rook still contributes geometric attack");
  check(t.square_flags[a2] & ThreatWhitePinnedAttacker, "diagnostic marks pinned geometric attacker");
  check((t.legal_capture_victims[WHITE] & (U64(1) << a2)) == 0,
        "geometric attack is not mislabeled as legal capture when pinned");

  check(p.set_fen("q6k/8/8/8/8/8/P6K/R7 w - - 0 1"), "one-blocker xray FEN accepted");
  t = extract_threat_reference(p);
  check(geometric_map_matches(p, t), "x-ray-position direct map matches Position::attacked");
  const int a8 = 56;
  check((t.square_flags[a8] & ThreatWhiteGeometric) == 0, "own pawn blocks the rook's direct attack");
  check(t.square_flags[a8] & ThreatWhiteXray, "rook behind one blocker is recorded as an x-ray");
  check(victim(t, WHITE, QUEEN, ThreatEnemyXray) == 1,
        "pure x-ray contributes to the independent enemy victim-state bin");
  check(victim(t, WHITE, QUEEN, ThreatAttackedEnemy) == 0,
        "pure x-ray does not pretend to be a direct attack");
  check((t.legal_capture_victims[WHITE] & (U64(1) << a8)) == 0,
        "x-ray does not imply immediate legal capture");

  check(p.set_fen("7k/8/8/3q4/8/2N1N3/8/K7 w - - 0 1"), "multiple-attacker FEN accepted");
  t = extract_threat_reference(p);
  check(geometric_map_matches(p, t), "multi-attacker map matches Position::attacked");
  const int d5 = 35;
  check(t.square_flags[d5] & ThreatWhiteMultiple, "two knights are counted as a multiple attack");
  check(victim(t, WHITE, QUEEN, ThreatEnemyMultiAttacked) == 1, "multiple attack is represented in victim-state bins");
  check(t.relations[WHITE][0 * 36 + int(KNIGHT) * 6 + int(QUEEN)] == 2,
        "attacker-victim relation histogram retains attacker type and multiplicity");

  check(p.set_fen(Position::START_FEN), "start FEN accepted");
  t = extract_threat_reference(p);
  check(geometric_map_matches(p, t), "start-position field map matches Position::attacked");
  check(t.legal_capture_victims[WHITE] == 0 && t.legal_capture_victims[BLACK] == 0,
        "start position has no legal capture target");
  check(t.square_flags[19] & ThreatWhiteGeometric,
        "compact field map retains a geometric attack on empty d3");
  check(t.enemy_attacked_king_ring[WHITE] <= 8 && t.enemy_attacked_king_ring[BLACK] <= 8,
        "king-ring attack counts are bounded");

  std::printf(failures ? "%d threat-feature checks failed\n" : "all threat-feature checks passed\n", failures);
  return failures ? 1 : 0;
}
