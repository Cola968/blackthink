#include "pawn_pair_features.hpp"
#include <cstdint>
#include <cstdio>
#include "movegen.hpp"

using namespace bt;
using namespace bt::research;
static int failures = 0;
static void check(bool ok, const char* message) {
  if (!ok) { ++failures; std::printf("FAIL: %s\n", message); }
}
static bool parity(const PawnPairAccumulator& acc, const Position& p) {
  return acc.initialized() && acc.counts() == extract_pawn_pair_features(p);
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
  acc.apply(p);
  if (!parity(acc, p)) return false;
  p.unmake(m, u);
  acc.apply(p);
  return parity(acc, p) && p.key() == before.key();
}
int main() {
  Position semantic;
  check(semantic.set_fen("7k/8/8/8/8/8/P1P5/K7 w - - 0 1"), "isolated/passed pawn FEN accepted");
  check(tag_count(semantic, WHITE, PAWN_ISOLATED, 1) == 2, "isolated tag distinguishes both isolated pawns");
  check(tag_count(semantic, WHITE, PAWN_PASSED, 1) == 2, "passed tag distinguishes unobstructed pawns");
  check(semantic.set_fen("7k/8/8/8/8/P7/P7/K7 w - - 0 1"), "doubled pawn FEN accepted");
  check(tag_count(semantic, WHITE, PAWN_DOUBLED, 1) == 1 && tag_count(semantic, WHITE, PAWN_DOUBLED, 2) == 1,
        "doubled tag marks both pawns on the file");
  check(semantic.set_fen("7k/8/8/8/8/1P6/P7/K7 w - - 0 1"), "pawn chain FEN accepted");
  check(tag_count(semantic, WHITE, PAWN_CHAINED, 1) == 1 && tag_count(semantic, WHITE, PAWN_CHAINED, 2) == 1,
        "chain tag marks both connected pawns");
  check(semantic.set_fen("7k/8/8/8/8/p7/P7/K7 w - - 0 1"), "blocked pawn FEN accepted");
  check(tag_count(semantic, WHITE, PAWN_BLOCKED, 1) == 1 && tag_count(semantic, WHITE, PAWN_PASSED, 1) == 0,
        "enemy pawn directly ahead marks blockade and prevents passed status");

  check(one_move_roundtrip("7k/8/8/3pP3/8/8/8/K7 w - d6 0 1", "e5d6"), "en passant updates pairs and tags");
  check(one_move_roundtrip("7k/P7/8/8/8/8/8/K7 w - - 0 1", "a7a8q"), "queen promotion removes the pawn feature");
  check(one_move_roundtrip("7k/P7/8/8/8/8/8/K7 w - - 0 1", "a7a8n"), "knight underpromotion");
  check(one_move_roundtrip("7k/P7/8/8/8/8/8/K7 w - - 0 1", "a7a8b"), "bishop underpromotion");
  check(one_move_roundtrip("7k/P7/8/8/8/8/8/K7 w - - 0 1", "a7a8r"), "rook underpromotion");
  check(one_move_roundtrip("1r5k/P7/8/8/8/8/8/K7 w - - 0 1", "a7b8q"), "capture-promotion updates both pawn sides");
  check(one_move_roundtrip("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1g1"), "kingside castling");
  check(one_move_roundtrip("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1c1"), "queenside castling");
  check(one_move_roundtrip("7k/8/8/8/3K4/8/8/8 w - - 0 1", "d4e4"), "White king crossing d/e mirror boundary");
  check(one_move_roundtrip("8/8/8/3k4/8/8/8/K7 b - - 0 1", "d5e5"), "Black king crossing d/e mirror boundary");

  Position p;
  check(p.set_fen(Position::START_FEN), "start FEN accepted");
  PawnPairAccumulator acc;
  acc.reset(p);
  check(parity(acc, p), "reset agrees with full reference extractor");
  Undo null_undo;
  p.make_null(null_undo);
  acc.apply(p);
  check(parity(acc, p), "null move preserves color-relative pawn features");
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
    p.make(m, undos[made++]);
    acc.apply(p);
    if (!parity(acc, p)) { check(false, "incremental counts match reference after fixed-seed make"); break; }
  }
  while (made) {
    const Move m = moves[--made];
    p.unmake(m, undos[made]);
    acc.apply(p);
    if (!parity(acc, p)) { check(false, "incremental counts match reference after fixed-seed unmake"); break; }
  }
  std::printf(failures ? "%d pawn-pair checks failed\n" : "all pawn-pair checks passed\n", failures);
  return failures ? 1 : 0;
}
