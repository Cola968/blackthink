#include "pawn_pair_features.hpp"
#include <cstdint>
#include <cstdio>
#include "movegen.hpp"

using namespace bt;
using namespace bt::research;
static int failures = 0;
static PawnDeltaStatsByKind all_delta_stats{};
static void check(bool ok, const char* message) {
  if (!ok) { ++failures; std::printf("FAIL: %s\n", message); }
}
static bool parity(const PawnPairAccumulator& acc, const Position& p) {
  return acc.initialized() && acc.counts() == extract_pawn_pair_features(p);
}
static bool compact_parity(const Position& p) {
  const PawnPairCounts full = extract_pawn_pair_features(p);
  CompactPawnPairCounts compact{};
  return compact_pawn_pair_features(full, compact) && expand_compact_pawn_pair_features(compact) == full;
}
static int tag_count(const Position& p, Color perspective, PawnStructureTag tag, int relative_rank) {
  return extract_pawn_pair_features(p)[perspective][pawn_tag_feature(tag, relative_rank)];
}
static bool one_move_roundtrip(const char* fen, const char* move_text) {
  Position p;
  if (!p.set_fen(fen)) return false;
  PawnPairAccumulator acc;
  acc.reset(p);
  const Move m = parse_uci_move(p, move_text);
  if (m == Move()) return false;
  const Position before = p;
  Undo u;
  p.make(m, u);
  const PawnTransitionKind kind = classify_pawn_transition(before, p, m);
  record_pawn_feature_delta(before, p, kind, PawnPairEncoding::Count, all_delta_stats);
  const bool diagnostic_ok = all_delta_stats[static_cast<int>(kind)].transitions > 0;
  const CompactPawnDelta delta = build_compact_pawn_delta(before, p, PawnPairEncoding::Count);
  bool unique_delta = delta.valid && delta.size <= 2 * PAWN_PAIR_FEATURES_COMPACT;
  for (int i = 0; i < delta.size; ++i)
    for (int j = i + 1; j < delta.size; ++j)
      if (delta.entries[i].perspective == delta.entries[j].perspective && delta.entries[i].bin == delta.entries[j].bin)
        unique_delta = false;
  acc.apply(p);
  if (!diagnostic_ok || !parity(acc, p) || !compact_parity(p)) return false;
  p.unmake(m, u);
  const CompactPawnDelta reverse = build_compact_pawn_delta(p, before, PawnPairEncoding::Count);
  bool reversible_delta = unique_delta && reverse.valid && reverse.size == delta.size;
  if (reversible_delta)
    for (int i = 0; i < delta.size; ++i)
      reversible_delta = reversible_delta && reverse.entries[i].perspective == delta.entries[i].perspective &&
                         reverse.entries[i].bin == delta.entries[i].bin &&
                         reverse.entries[i].count_delta == -delta.entries[i].count_delta;
  acc.apply(p);
  return diagnostic_ok && reversible_delta && parity(acc, p) && compact_parity(p) && p.key() == before.key();
}
int main() {
  Position semantic;
  check(semantic.set_fen("7k/8/8/8/8/8/P1P5/K7 w - - 0 1"), "isolated/passed pawn FEN accepted");
  check(compact_parity(semantic), "isolated/passed position compacts losslessly");
  check(tag_count(semantic, WHITE, PAWN_ISOLATED, 1) == 2, "isolated tag distinguishes both isolated pawns");
  check(tag_count(semantic, WHITE, PAWN_PASSED, 1) == 2, "passed tag distinguishes unobstructed pawns");
  check(semantic.set_fen("7k/8/8/8/8/P7/P7/K7 w - - 0 1"), "doubled pawn FEN accepted");
  check(compact_parity(semantic), "doubled position compacts losslessly");
  check(tag_count(semantic, WHITE, PAWN_DOUBLED, 1) == 1 && tag_count(semantic, WHITE, PAWN_DOUBLED, 2) == 1,
        "doubled tag marks both pawns on the file");
  check(semantic.set_fen("7k/8/8/8/8/1P6/P7/K7 w - - 0 1"), "pawn chain FEN accepted");
  check(compact_parity(semantic), "chain position compacts losslessly");
  check(tag_count(semantic, WHITE, PAWN_CHAINED, 1) == 1 && tag_count(semantic, WHITE, PAWN_CHAINED, 2) == 1,
        "chain tag marks both connected pawns");
  check(semantic.set_fen("7k/8/8/8/8/p7/P7/K7 w - - 0 1"), "blocked pawn FEN accepted");
  check(compact_parity(semantic), "blocked position compacts losslessly");
  check(tag_count(semantic, WHITE, PAWN_BLOCKED, 1) == 1 && tag_count(semantic, WHITE, PAWN_PASSED, 1) == 0,
        "enemy pawn directly ahead marks blockade and prevents passed status");

  check(one_move_roundtrip("7k/8/8/3pP3/8/8/8/K7 w - d6 0 1", "e5d6"), "en passant updates pairs and tags");
  check(one_move_roundtrip("7k/P7/8/8/8/8/8/K7 w - - 0 1", "a7a8q"), "queen promotion removes the pawn feature");
  check(one_move_roundtrip("7k/P7/8/8/8/8/8/K7 w - - 0 1", "a7a8n"), "knight underpromotion");
  check(one_move_roundtrip("7k/P7/8/8/8/8/8/K7 w - - 0 1", "a7a8b"), "bishop underpromotion");
  check(one_move_roundtrip("7k/P7/8/8/8/8/8/K7 w - - 0 1", "a7a8r"), "rook underpromotion");
  check(one_move_roundtrip("1r5k/P7/8/8/8/8/8/K7 w - - 0 1", "a7b8q"), "capture-promotion updates both pawn sides");
  check(one_move_roundtrip("1r5k/8/8/8/8/8/8/KR6 w - - 0 1", "b1b8"), "ordinary capture updates pair counts");
  check(one_move_roundtrip("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1g1"), "kingside castling");
  check(one_move_roundtrip("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1c1"), "queenside castling");
  check(one_move_roundtrip("7k/8/8/8/3K4/8/8/8 w - - 0 1", "d4e4"), "White king crossing d/e mirror boundary");
  check(one_move_roundtrip("8/8/8/3k4/8/8/8/K7 b - - 0 1", "d5e5"), "Black king crossing d/e mirror boundary");

  Position p;
  check(p.set_fen(Position::START_FEN), "start FEN accepted");
  PawnPairAccumulator acc;
  acc.reset(p);
  check(parity(acc, p), "reset agrees with full reference extractor");
  check(compact_parity(p), "277-bin compaction roundtrips the legal start position");
  const PawnPairCounts raw = extract_pawn_pair_features(p);
  const PawnPairCounts binary = encode_pawn_pair_features(raw, PawnPairEncoding::Binary);
  const PawnPairCounts capped = encode_pawn_pair_features(raw, PawnPairEncoding::Saturated2);
  for (int side = 0; side < 2; ++side)
    for (int i = 0; i < PAWN_PAIR_FEATURES; ++i) {
      check(binary[side][i] == 0 || binary[side][i] == 1, "binary encoding is bounded to 0/1");
      check(capped[side][i] >= 0 && capped[side][i] <= 2, "saturated count encoding is bounded to 0/2");
    }
  Position moved = p;
  const Move e4 = parse_uci_move(moved, "e2e4");
  Undo e4_undo;
  moved.make(e4, e4_undo);
  PawnDeltaStatsByKind delta_stats{};
  record_pawn_feature_delta(p, moved, PawnTransitionKind::PawnMove, PawnPairEncoding::Count, delta_stats);
  check(delta_stats[static_cast<int>(PawnTransitionKind::PawnMove)].transitions == 1 &&
        delta_stats[static_cast<int>(PawnTransitionKind::PawnMove)].max_changed_bins > 0,
        "diagnostic records changed-bin count for a pawn move");
  check(compact_parity(moved), "277-bin compaction roundtrips after a pawn move");
  Undo null_undo;
  p.make_null(null_undo);
  acc.apply(p);
  PawnDeltaStatsByKind null_stats{};
  record_pawn_feature_delta(p, p, PawnTransitionKind::NullMove, PawnPairEncoding::Count, all_delta_stats);
  check(all_delta_stats[static_cast<int>(PawnTransitionKind::NullMove)].transitions == 1,
        "diagnostic can record a null move separately");
  check(parity(acc, p) && compact_parity(p), "null move preserves color-relative pawn features");
  p.unmake_null(null_undo);
  acc.apply(p);
  check(parity(acc, p), "null unmake restores pawn-pair features");

  std::uint64_t rng = 0x6a09e667f3bcc909ULL;
  auto next = [&]() { rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; return rng; };
  Move moves[160];
  Undo undos[160];
  int made = 0;
  for (int ply = 0; ply < 160; ++ply) {
    MoveList legal;
    generate_legal(p, legal);
    if (!legal.n) break;
    const Move m = legal.m[next() % std::uint64_t(legal.n)];
    moves[made] = m;
    const Position before = p;
    p.make(m, undos[made]);
    record_pawn_feature_delta(before, p, classify_pawn_transition(before, p, m), PawnPairEncoding::Count, all_delta_stats);
    ++made;
    acc.apply(p);
    if (!parity(acc, p) || !compact_parity(p)) { check(false, "incremental and compact features match reference after fixed-seed make"); break; }
  }
  while (made) {
    const Move m = moves[--made];
    p.unmake(m, undos[made]);
    acc.apply(p);
    if (!parity(acc, p) || !compact_parity(p)) { check(false, "incremental and compact features match reference after fixed-seed unmake"); break; }
  }
  for (int k = 0; k < static_cast<int>(PawnTransitionKind::Count); ++k) {
    const PawnDeltaStats& s = all_delta_stats[k];
    if (s.transitions) std::printf("delta kind %d: transitions=%llu mean_bins=%.3f max_bins=%u\n", k,
      static_cast<unsigned long long>(s.transitions), s.average_changed_bins(), unsigned(s.max_changed_bins));
  }
  std::printf(failures ? "%d pawn-pair checks failed\n" : "all pawn-pair checks passed\n", failures);
  return failures ? 1 : 0;
}
