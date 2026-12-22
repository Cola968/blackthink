#include "threat_features.hpp"
#include <algorithm>
#include <cstdlib>
#include "movegen.hpp"

namespace bt::research {
namespace {
bool attacks_square(const Position& pos, int from, int to, int piece) {
  if (from == to) return false;
  const int df = to % 8 - from % 8;
  const int dr = to / 8 - from / 8;
  const int adf = std::abs(df), adr = std::abs(dr);
  switch (type_of(piece)) {
    case PAWN:
      return adf == 1 && dr == (color_of(piece) == WHITE ? 1 : -1);
    case KNIGHT:
      return (adf == 1 && adr == 2) || (adf == 2 && adr == 1);
    case KING:
      return std::max(adf, adr) == 1;
    case BISHOP:
    case ROOK:
    case QUEEN: {
      const bool diagonal = adf == adr;
      const bool straight = df == 0 || dr == 0;
      const PieceType pt = type_of(piece);
      if ((pt == BISHOP && !diagonal) || (pt == ROOK && !straight) ||
          (pt == QUEEN && !diagonal && !straight)) return false;
      const int sf = (df > 0) - (df < 0), sr = (dr > 0) - (dr < 0);
      for (int f = from % 8 + sf, r = from / 8 + sr; f != to % 8 || r != to / 8; f += sf, r += sr)
        if (pos.piece_on(r * 8 + f) != NO_PIECE) return false;
      return true;
    }
    default:
      return false;
  }
}

struct AttackSummary {
  int count = 0;
  bool pinned = false;
};
AttackSummary geometric_attackers(const Position& pos, int target, Color by, U64 pinned) {
  AttackSummary out;
  for (int from = 0; from < 64; ++from) {
    const int piece = pos.piece_on(from);
    if (piece == NO_PIECE || color_of(piece) != by || !attacks_square(pos, from, target, piece)) continue;
    ++out.count;
    out.pinned = out.pinned || ((pinned >> from) & 1ULL);
  }
  return out;
}

bool xray_attack(const Position& pos, int target, Color by) {
  constexpr int dirs[8][2] = {{1,0},{-1,0},{0,1},{0,-1},{1,1},{1,-1},{-1,1},{-1,-1}};
  for (int i = 0; i < 8; ++i) {
    const int df = dirs[i][0], dr = dirs[i][1];
    const bool diagonal = df != 0 && dr != 0;
    int f = target % 8 + df, r = target / 8 + dr;
    bool saw_blocker = false;
    while (f >= 0 && f < 8 && r >= 0 && r < 8) {
      const int sq = r * 8 + f, piece = pos.piece_on(sq);
      if (piece != NO_PIECE) {
        if (!saw_blocker) saw_blocker = true;
        else {
          if (color_of(piece) == by) {
            const PieceType pt = type_of(piece);
            if (pt == QUEEN || (diagonal && pt == BISHOP) || (!diagonal && pt == ROOK)) return true;
          }
          break;
        }
      }
      f += df; r += dr;
    }
  }
  return false;
}
int victim_feature(PieceType victim, ThreatVictimState state) {
  return int(victim) * THREAT_STATE_KINDS + int(state);
}
int relation_feature(Color attacker, Color pov, PieceType attacker_type, PieceType victim_type) {
  const int relative_side = attacker == pov ? 0 : 1;
  return relative_side * 36 + int(attacker_type) * 6 + int(victim_type);
}
}  // namespace

ThreatReference extract_threat_reference(Position pos) {
  ThreatReference out;
  const U64 white_pins = pos.absolute_pins(WHITE), black_pins = pos.absolute_pins(BLACK);
  for (int target = 0; target < 64; ++target) {
    const int victim = pos.piece_on(target);
    const AttackSummary by_white = geometric_attackers(pos, target, WHITE, white_pins);
    const AttackSummary by_black = geometric_attackers(pos, target, BLACK, black_pins);
    const AttackSummary attacks[2] = {by_white, by_black};
    const bool xrays[2] = {xray_attack(pos, target, WHITE), xray_attack(pos, target, BLACK)};
    std::uint16_t flags = 0;
    if (by_white.count) flags |= ThreatWhiteGeometric;
    if (by_black.count) flags |= ThreatBlackGeometric;
    if (by_white.count >= 2) flags |= ThreatWhiteMultiple;
    if (by_black.count >= 2) flags |= ThreatBlackMultiple;
    if (xrays[WHITE]) flags |= ThreatWhiteXray;
    if (xrays[BLACK]) flags |= ThreatBlackXray;
    if (by_white.pinned) flags |= ThreatWhitePinnedAttacker;
    if (by_black.pinned) flags |= ThreatBlackPinnedAttacker;
    out.square_flags[target] = flags;
    if (victim == NO_PIECE) continue;  // square map includes empty targets; victim bins do not
    const Color owner = color_of(victim);
    const PieceType victim_type = type_of(victim);

    for (int pov_i = 0; pov_i < 2; ++pov_i) {
      const Color pov = Color(pov_i), enemy = ~pov;
      const AttackSummary ours = attacks[pov], theirs = attacks[enemy];
      for (int color_i = 0; color_i < 2; ++color_i) {
        const Color attacker = Color(color_i);
        for (int from = 0; from < 64; ++from) {
          const int piece = pos.piece_on(from);
          if (piece == NO_PIECE || color_of(piece) != attacker ||
              !attacks_square(pos, from, target, piece)) continue;
          ++out.relations[pov_i][relation_feature(attacker, pov, type_of(piece), victim_type)];
        }
      }
      // A one-blocker x-ray is an independent feature, even without a direct attack.
      if (owner == enemy && xrays[pov])
        ++out.victim_state[pov_i][victim_feature(victim_type, ThreatEnemyXray)];
      if (owner == enemy && ours.count) {
        ++out.victim_state[pov_i][victim_feature(victim_type, ThreatAttackedEnemy)];
        if (theirs.count) ++out.victim_state[pov_i][victim_feature(victim_type, ThreatEnemyDefended)];
        else ++out.victim_state[pov_i][victim_feature(victim_type, ThreatEnemyLoose)];
        if (ours.count >= 2) ++out.victim_state[pov_i][victim_feature(victim_type, ThreatEnemyMultiAttacked)];
        if (ours.pinned) ++out.victim_state[pov_i][victim_feature(victim_type, ThreatEnemyPinnedAttacker)];
      } else if (owner == pov && theirs.count) {
        ++out.victim_state[pov_i][victim_feature(victim_type, ThreatOwnUnderAttack)];
        if (!ours.count) ++out.victim_state[pov_i][victim_feature(victim_type, ThreatOwnLoose)];
      }
    }
  }

  for (int pov_i = 0; pov_i < 2; ++pov_i) {
    const int king = pos.king_sq(Color(pov_i));
    for (int df = -1; df <= 1; ++df)
      for (int dr = -1; dr <= 1; ++dr) {
        if (!df && !dr) continue;
        const int file = king % 8 + df, rank = king / 8 + dr;
        if (file < 0 || file >= 8 || rank < 0 || rank >= 8) continue;
        if (pos.attacked(rank * 8 + file, Color(pov_i ^ 1))) ++out.enemy_attacked_king_ring[pov_i];
      }
  }

  // Geometric attack is not proof of a legal capture. This mask is deliberately populated
  // only from legal tactical moves for the actual side to move.
  MoveList tactical;
  generate_legal_tactical(pos, tactical);
  for (const Move move : tactical) {
    if (!move.is_capture()) continue;
    int victim_sq = move.to();
    if (move.flags() == EP_CAPTURE) victim_sq += pos.side == WHITE ? -8 : 8;
    if (victim_sq >= 0 && victim_sq < 64) out.legal_capture_victims[pos.side] |= U64(1) << victim_sq;
  }
  return out;
}
}  // namespace bt::research
