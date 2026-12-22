#include "pawn_pair_features.hpp"
#include <bit>
#include <cstdlib>

#include "nnue.hpp"

namespace bt::research {
namespace {
constexpr int CROSS_BASE = PAWN_SAME_RELATIONS;
constexpr int TAG_BASE = PAWN_SAME_RELATIONS + PAWN_CROSS_RELATIONS;
enum Tag : int { ISOLATED = 0, DOUBLED = 1, CHAINED = 2, PASSED = 3, PAWN_BLOCKED = 4 };
struct Coord { int file; int rank; };

Coord view_coord(const Position& p, Color perspective, int sq) {
  const bool mirror = nnue::king_state(int(perspective), p.king_sq(perspective), true).mirror;
  int file = sq % 8;
  if (mirror) file = 7 - file;
  const int raw_rank = sq / 8;
  return {file, perspective == WHITE ? raw_rank : 7 - raw_rank};
}

int same_relation_id(const Position& p, Color perspective, int first, int second) {
  Coord a = view_coord(p, perspective, first), b = view_coord(p, perspective, second);
  if (a.rank * 8 + a.file > b.rank * 8 + b.file) { const Coord tmp = a; a = b; b = tmp; }
  return (b.file - a.file + 7) * 8 + (b.rank - a.rank);
}
int cross_relation_id(const Position& p, Color perspective, int own_sq, int enemy_sq) {
  const Coord own = view_coord(p, perspective, own_sq), enemy = view_coord(p, perspective, enemy_sq);
  return CROSS_BASE + (enemy.file - own.file + 7) * 15 + (enemy.rank - own.rank + 7);
}

template <class Emit>
void emit_pairs(const Position& p, Color perspective, U64 changed, int sign, Emit emit) {
  const U64 own = p.pieces(perspective, PAWN), enemy = p.pieces(~perspective, PAWN);
  for (U64 a_bits = own; a_bits; a_bits &= a_bits - 1) {
    const int a = std::countr_zero(a_bits);
    for (U64 b_bits = own; b_bits; b_bits &= b_bits - 1) {
      const int b = std::countr_zero(b_bits);
      if (b <= a || (!((changed >> a) & 1ULL) && !((changed >> b) & 1ULL))) continue;
      emit(same_relation_id(p, perspective, a, b), sign);
    }
    for (U64 b_bits = enemy; b_bits; b_bits &= b_bits - 1) {
      const int b = std::countr_zero(b_bits);
      if (!((changed >> a) & 1ULL) && !((changed >> b) & 1ULL)) continue;
      emit(cross_relation_id(p, perspective, a, b), sign);
    }
  }
}

bool own_on_file(U64 pawns, int file, int except_sq = -1) {
  for (U64 bits = pawns; bits; bits &= bits - 1) {
    const int sq = std::countr_zero(bits);
    if (sq != except_sq && sq % 8 == file) return true;
  }
  return false;
}
bool own_on_adjacent_file(U64 pawns, int file, int except_sq = -1) {
  return (file > 0 && own_on_file(pawns, file - 1, except_sq)) ||
         (file < 7 && own_on_file(pawns, file + 1, except_sq));
}

template <class Emit>
void emit_tags_for_pawn(const Position& p, Color perspective, int sq, int sign, Emit emit) {
  if (p.piece_on(sq) != make_piece(perspective, PAWN)) return;
  const int file = sq % 8, raw_rank = sq / 8;
  const int relative_rank = perspective == WHITE ? raw_rank : 7 - raw_rank;
  const U64 own = p.pieces(perspective, PAWN), enemy = p.pieces(~perspective, PAWN);
  auto tag = [&](Tag t) { emit(TAG_BASE + int(t) * 8 + relative_rank, sign); };
  if (!own_on_adjacent_file(own, file, sq)) tag(ISOLATED);
  if (own_on_file(own, file, sq)) tag(DOUBLED);

  bool chained = false;
  for (U64 bits = own; bits && !chained; bits &= bits - 1) {
    const int other = std::countr_zero(bits);
    if (other == sq || std::abs((other % 8) - file) != 1) continue;
    const int other_rank = perspective == WHITE ? other / 8 : 7 - other / 8;
    if (std::abs(other_rank - relative_rank) == 1) chained = true;
  }
  if (chained) tag(CHAINED);

  bool enemy_ahead = false, directly_blocked = false;
  for (U64 bits = enemy; bits; bits &= bits - 1) {
    const int other = std::countr_zero(bits), other_file = other % 8;
    const int other_rank = perspective == WHITE ? other / 8 : 7 - other / 8;
    if (std::abs(other_file - file) > 1 || other_rank <= relative_rank) continue;
    enemy_ahead = true;
    if (other_file == file && other_rank == relative_rank + 1) directly_blocked = true;
  }
  if (!enemy_ahead) tag(PASSED);
  if (directly_blocked) tag(PAWN_BLOCKED);
}

template <class Emit>
void emit_all_tags(const Position& p, Color perspective, U64 files, int sign, Emit emit) {
  for (int sq = 0; sq < 64; ++sq)
    if ((files >> (sq % 8)) & 1ULL) emit_tags_for_pawn(p, perspective, sq, sign, emit);
}
U64 changed_pawns(const Position& before, const Position& after) {
  return (before.pieces(WHITE, PAWN) ^ after.pieces(WHITE, PAWN)) |
         (before.pieces(BLACK, PAWN) ^ after.pieces(BLACK, PAWN));
}
U64 affected_files(U64 changed) {
  U64 files = 0;
  while (changed) {
    const int f = std::countr_zero(changed) % 8;
    changed &= changed - 1;
    files |= U64(1) << f;
    if (f > 0) files |= U64(1) << (f - 1);
    if (f < 7) files |= U64(1) << (f + 1);
  }
  return files;
}
void extract_one(const Position& p, Color perspective, std::array<std::int16_t, PAWN_PAIR_FEATURES>& out) {
  auto emit = [&](int id, int sign) { out[id] = std::int16_t(out[id] + sign); };
  emit_pairs(p, perspective, ~U64(0), 1, emit);
  emit_all_tags(p, perspective, 0xff, 1, emit);
}
}  // namespace

PawnPairCounts extract_pawn_pair_features(const Position& pos) {
  PawnPairCounts out{};
  extract_one(pos, WHITE, out[WHITE]);
  extract_one(pos, BLACK, out[BLACK]);
  return out;
}
void PawnPairAccumulator::reset(const Position& pos) {
  position_ = pos;
  counts_ = extract_pawn_pair_features(pos);
  initialized_ = true;
}
void PawnPairAccumulator::apply(const Position& after) {
  if (!initialized_) { reset(after); return; }
  const U64 changed = changed_pawns(position_, after);
  if (!changed) {
    // A king crossing the A3 file-mirror boundary changes the pair coordinates even when
    // no pawn moved; refresh only the affected perspective in that case.
    for (int p = WHITE; p <= BLACK; ++p) {
      const Color perspective = Color(p);
      const bool old_mirror = nnue::king_state(p, position_.king_sq(perspective), true).mirror;
      const bool new_mirror = nnue::king_state(p, after.king_sq(perspective), true).mirror;
      if (old_mirror != new_mirror) {
        counts_[p].fill(0);
        extract_one(after, perspective, counts_[p]);
      }
    }
    position_ = after;
    return;
  }
  const U64 files = affected_files(changed);
  for (int p = WHITE; p <= BLACK; ++p) {
    const Color perspective = Color(p);
    const bool old_mirror = nnue::king_state(p, position_.king_sq(perspective), true).mirror;
    const bool new_mirror = nnue::king_state(p, after.king_sq(perspective), true).mirror;
    if (old_mirror != new_mirror) {
      counts_[p].fill(0);
      extract_one(after, perspective, counts_[p]);
      continue;
    }
    auto emit = [&](int id, int sign) { counts_[p][id] = std::int16_t(counts_[p][id] + sign); };
    emit_pairs(position_, perspective, changed, -1, emit);
    emit_all_tags(position_, perspective, files, -1, emit);
    emit_pairs(after, perspective, changed, 1, emit);
    emit_all_tags(after, perspective, files, 1, emit);
  }
  position_ = after;
}
}  // namespace bt::research
