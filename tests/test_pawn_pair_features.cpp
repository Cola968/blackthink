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
  const Position after = p;
  const PawnTransitionKind kind = classify_pawn_transition(before, after, m);
  auto& stats = all_delta_stats[static_cast<int>(kind)];
  const auto transitions_before = stats.transitions;
  record_pawn_feature_delta(before, after, kind, PawnPairEncoding::Count, all_delta_stats);
  const bool diagnostic_ok = stats.transitions == transitions_before + 1;
  acc.apply(after);
  if (!diagnostic_ok || !parity(acc, after) || !compact_parity(after)) return false;
  p.unmake(m, u);
  for (auto encoding : {PawnPairEncoding::Count, PawnPairEncoding::Binary, PawnPairEncoding::Saturated2}) {
    CompactPawnPairCounts expected_before{}, expected_after{};
    if (!compact_pawn_pair_features(encode_pawn_pair_features(extract_pawn_pair_features(before), encoding), expected_before) ||
        !compact_pawn_pair_features(encode_pawn_pair_features(extract_pawn_pair_features(after), encoding), expected_after))
      return false;
    const auto delta = build_compact_pawn_delta(before, after, encoding);
    const auto reverse = build_compact_pawn_delta(after, p, encoding);
    if (!delta.valid || !reverse.valid || reverse.size != delta.size ||
        delta.size > 2 * PAWN_PAIR_FEATURES_COMPACT) return false;
    auto reconstructed = expected_before;
    for (int i = 0; i < delta.size; ++i) {
      const auto& d = delta.entries[i];
      const auto& r = reverse.entries[i];
      if (d.perspective >= 2 || d.bin >= PAWN_PAIR_FEATURES_COMPACT || !d.count_delta ||
          r.perspective != d.perspective || r.bin != d.bin || r.count_delta != -d.count_delta)
        return false;
      for (int j = i + 1; j < delta.size; ++j)
        if (d.perspective == delta.entries[j].perspective && d.bin == delta.entries[j].bin)
          return false;
      reconstructed[d.perspective][d.bin] += d.count_delta;
    }
    if (reconstructed != expected_after) return false;
    for (int i = 0; i < reverse.size; ++i) {
      const auto& r = reverse.entries[i];
      reconstructed[r.perspective][r.bin] += r.count_delta;
    }
    if (reconstructed != expected_before) return false;
  }
  acc.apply(p);
  return parity(acc, p) && compact_parity(p) && p.key() == before.key();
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
  check(one_move_roundtrip("7k/1p6/8/8/8/8/8/KR6 w - - 0 1", "b1b7"), "ordinary capture of a pawn updates pair counts");
  check(one_move_roundtrip("1r5k/8/8/8/8/8/8/KR6 w - - 0 1", "b1b8"), "ordinary non-pawn capture preserves pawn counts");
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
  const Position before_null = p;
  Undo null_undo;
  p.make_null(null_undo);
  acc.apply(p);
  record_pawn_feature_delta(before_null, p, PawnTransitionKind::NullMove, PawnPairEncoding::Count, all_delta_stats);
  check(all_delta_stats[static_cast<int>(PawnTransitionKind::NullMove)].transitions == 1 &&
        all_delta_stats[static_cast<int>(PawnTransitionKind::NullMove)].max_changed_bins == 0,
        "diagnostic can record a real null move with zero changed bins");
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
