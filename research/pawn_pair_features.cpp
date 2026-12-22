#include "pawn_pair_features.hpp"
#include <algorithm>
#include <bit>
#include <cstdlib>

#include "nnue.hpp"

namespace bt::research {
namespace {
constexpr int CROSS_BASE = PAWN_SAME_RELATIONS;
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
  auto tag = [&](PawnStructureTag t) { emit(pawn_tag_feature(t, relative_rank), sign); };
  if (!own_on_adjacent_file(own, file, sq)) tag(PAWN_ISOLATED);
  if (own_on_file(own, file, sq)) tag(PAWN_DOUBLED);

  bool chained = false;
  for (U64 bits = own; bits && !chained; bits &= bits - 1) {
    const int other = std::countr_zero(bits);
    if (other == sq || std::abs((other % 8) - file) != 1) continue;
    const int other_rank = perspective == WHITE ? other / 8 : 7 - other / 8;
    if (std::abs(other_rank - relative_rank) == 1) chained = true;
  }
  if (chained) tag(PAWN_CHAINED);

  bool enemy_ahead = false, directly_blocked = false;
  for (U64 bits = enemy; bits; bits &= bits - 1) {
    const int other = std::countr_zero(bits), other_file = other % 8;
    const int other_rank = perspective == WHITE ? other / 8 : 7 - other / 8;
    if (std::abs(other_file - file) > 1 || other_rank <= relative_rank) continue;
    enemy_ahead = true;
    if (other_file == file && other_rank == relative_rank + 1) directly_blocked = true;
  }
  if (!enemy_ahead) tag(PAWN_PASSED);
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

PawnPairCounts encode_pawn_pair_features(const PawnPairCounts& raw, PawnPairEncoding encoding) {
  PawnPairCounts out = raw;
  if (encoding == PawnPairEncoding::Count) return out;
  for (auto& perspective : out)
    for (auto& value : perspective) {
      const int nonnegative = std::max(0, int(value));
      value = std::int16_t(encoding == PawnPairEncoding::Binary ? (nonnegative != 0) : std::min(2, nonnegative));
    }
  return out;
}

bool compact_pawn_pair_features(const PawnPairCounts& full, CompactPawnPairCounts& compact) {
  compact = {};
  for (int p = 0; p < 2; ++p) {
    // Same-side pairs are canonicalized by relative rank then file: same-rank df is 1..7;
    // higher-rank pairs have dr=1..5 and any signed file displacement.
    for (int df = -7; df <= 7; ++df) {
      for (int dr = 0; dr <= 7; ++dr) {
        const int old_id = (df + 7) * 8 + dr;
        int new_id = -1;
        if (dr == 0 && df > 0) new_id = df - 1;
        else if (dr >= 1 && dr <= 5) new_id = 7 + (dr - 1) * 15 + (df + 7);
        if (new_id < 0) {
          if (full[p][old_id] != 0) return false;
        } else compact[p][new_id] = full[p][old_id];
      }
    }
    // Own-to-enemy relative rank difference is -5..5 for legal pawns on relative ranks 1..6.
    for (int df = -7; df <= 7; ++df) {
      for (int dr = -7; dr <= 7; ++dr) {
        const int old_id = PAWN_SAME_RELATIONS + (df + 7) * 15 + (dr + 7);
        if (dr < -5 || dr > 5) {
          if (full[p][old_id] != 0) return false;
        } else compact[p][82 + (df + 7) * 11 + (dr + 5)] = full[p][old_id];
      }
    }
    for (int tag = 0; tag < 5; ++tag) {
      for (int rank = 0; rank < 8; ++rank) {
        const int old_id = PAWN_TAG_BASE + tag * 8 + rank;
        if (rank == 0 || rank == 7) {
          if (full[p][old_id] != 0) return false;
        } else compact[p][247 + tag * 6 + rank - 1] = full[p][old_id];
      }
    }
  }
  return true;
}

PawnPairCounts expand_compact_pawn_pair_features(const CompactPawnPairCounts& compact) {
  PawnPairCounts full{};
  for (int p = 0; p < 2; ++p) {
    for (int df = 1; df <= 7; ++df)
      full[p][(df + 7) * 8] = compact[p][df - 1];
    for (int dr = 1; dr <= 5; ++dr)
      for (int df = -7; df <= 7; ++df)
        full[p][(df + 7) * 8 + dr] = compact[p][7 + (dr - 1) * 15 + (df + 7)];
    for (int df = -7; df <= 7; ++df)
      for (int dr = -5; dr <= 5; ++dr)
        full[p][PAWN_SAME_RELATIONS + (df + 7) * 15 + (dr + 7)] =
            compact[p][82 + (df + 7) * 11 + (dr + 5)];
    for (int tag = 0; tag < 5; ++tag)
      for (int rank = 1; rank <= 6; ++rank)
        full[p][PAWN_TAG_BASE + tag * 8 + rank] = compact[p][247 + tag * 6 + rank - 1];
  }
  return full;
}

PawnTransitionKind classify_pawn_transition(const Position& before, const Position& after, Move move) {
  if (move.flags() == EP_CAPTURE) return PawnTransitionKind::EnPassant;
  if (move.is_promo()) return PawnTransitionKind::Promotion;
  if (move.is_capture()) return PawnTransitionKind::Capture;
  if (before.piece_on(move.from()) != NO_PIECE && type_of(before.piece_on(move.from())) == PAWN)
    return PawnTransitionKind::PawnMove;
  for (int p = 0; p < 2; ++p) {
    const Color side = Color(p);
    if (nnue::king_state(p, before.king_sq(side), true).mirror !=
        nnue::king_state(p, after.king_sq(side), true).mirror) return PawnTransitionKind::MirrorChange;
  }
  return PawnTransitionKind::NonPawnMove;
}

CompactPawnDelta build_compact_pawn_delta(const Position& before, const Position& after, PawnPairEncoding encoding) {
  CompactPawnDelta delta;
  CompactPawnPairCounts before_compact{}, after_compact{};
  if (!compact_pawn_pair_features(encode_pawn_pair_features(extract_pawn_pair_features(before), encoding), before_compact) ||
      !compact_pawn_pair_features(encode_pawn_pair_features(extract_pawn_pair_features(after), encoding), after_compact)) {
    delta.valid = false;
    return delta;
  }
  for (int p = 0; p < 2; ++p)
    for (int bin = 0; bin < PAWN_PAIR_FEATURES_COMPACT; ++bin) {
      const int change = int(after_compact[p][bin]) - int(before_compact[p][bin]);
      if (!change) continue;
      delta.entries[delta.size++] = {std::uint8_t(p), std::uint16_t(bin), std::int16_t(change)};
    }
  return delta;
}

void record_pawn_feature_delta(const Position& before, const Position& after, PawnTransitionKind kind,
                               PawnPairEncoding encoding, PawnDeltaStatsByKind& stats) {
  const int k = static_cast<int>(kind);
  if (k < 0 || k >= static_cast<int>(PawnTransitionKind::Count)) return;
  const PawnPairCounts a = encode_pawn_pair_features(extract_pawn_pair_features(before), encoding);
  const PawnPairCounts b = encode_pawn_pair_features(extract_pawn_pair_features(after), encoding);
  std::uint16_t changed = 0;
  for (int p = 0; p < 2; ++p)
    for (int i = 0; i < PAWN_PAIR_FEATURES; ++i)
      if (a[p][i] != b[p][i]) ++changed;
  PawnDeltaStats& dst = stats[k];
  ++dst.transitions;
  dst.changed_bins += changed;
  dst.max_changed_bins = std::max(dst.max_changed_bins, changed);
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
