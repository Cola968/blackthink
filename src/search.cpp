#include <bit>
#include "search.hpp"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstring>
#include "eval.hpp"
#include "evaluator.hpp"
#include "see.hpp"

namespace bt {

std::string format_score(int s) {
  if (s >= VALUE_MATE_BOUND) return "mate " + std::to_string((VALUE_MATE - s + 1) / 2);
  if (s <= -VALUE_MATE_BOUND) return "mate -" + std::to_string((VALUE_MATE + s) / 2);
  return "cp " + std::to_string(s);
}

void Search::clear() {
  std::memset(history_, 0, sizeof(history_));
  std::fill(low_ply_history_.begin(), low_ply_history_.end(), std::int16_t(0));
  std::fill(pawn_history_.begin(), pawn_history_.end(), std::int16_t(0));
  std::fill(cont_.begin(), cont_.end(), std::int16_t(0));
  std::memset(corr_pawn_, 0, sizeof(corr_pawn_));
  std::memset(corr_nonpawn_, 0, sizeof(corr_nonpawn_));
  std::memset(corr_cont_, 0, sizeof(corr_cont_));
  std::memset(corr_minor_, 0, sizeof(corr_minor_));
  std::memset(corr_major_, 0, sizeof(corr_major_));
  std::fill(corr_cont2_.begin(), corr_cont2_.end(), std::int16_t(0));
  std::memset(capt_hist_, 0, sizeof(capt_hist_));
  for (auto& k : killers_) k[0] = k[1] = Move();
  if (!helper_id_) tt.clear();
}

static std::int64_t now_ms() {
  return std::chrono::duration_cast<std::chrono::milliseconds>(
             std::chrono::steady_clock::now().time_since_epoch()).count();
}

void Search::prepare_clock(bool ponder) {
  start_ms_ = now_ms();
  pondering = ponder;
}

void Search::ponderhit() {
  if (!pondering) return;
  // The clock for our move starts when the opponent actually plays the predicted move.
  start_ms_ = now_ms();
  pondering = false;
}

std::int64_t Search::elapsed_ms() const { return now_ms() - start_ms_; }

std::uint64_t Search::nps() const {
  auto us = std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now() - start_tp_).count();
  return us > 0 ? nodes_ * 1000000ULL / std::uint64_t(us) : 0;
}

void Search::check_limits() {
  // A node limit never cuts the depth-1 iteration: without it a tiny limit yields no 'info' line and an unsearched move
  // (found by the NNUE data generator, docs/V0.5/PIPELINE-REVIEW.md item 10). Time limits remain independent of the node-limit exception.
  if (limits_.nodes && nodes_ >= limits_.nodes && first_iteration_done_) stop = true;
  if (hard_ms_ >= 0 && (nodes_ == 1 || (nodes_ & clock_check_mask_) == 0) &&
      !pondering && elapsed_ms() >= hard_ms_) stop = true;
}

bool Search::is_repetition() const {
  // A repetition of a position on the current search path (root included) is scored as a
  // draw, because the side that repeated could keep repeating. A position that only occurred
  // earlier in the game needs a genuine threefold repetition (two earlier occurrences).
  int n = int(keys_.size());
  int limit = std::min(pos_.halfmove, n - 1);
  U64 k = keys_.back();
  int earlier = 0;
  for (int i = 4; i <= limit; i += 2) {
    int idx = n - 1 - i;
    if (keys_[idx] != k) continue;
    if (idx >= root_index_) return true;
    if (++earlier >= 2) return true;
  }
  return false;
}

// --- V0.4 techniques re-tested under NNUE (ported from claude/search-v04: e1021b1 hist, fae06a8 cont, 345689e lmrh, 63d29b5 corr) ---
static constexpr int HISTORY_MAX = 16384;
static int history_bonus(int depth) { return std::min(170 * depth - 80, 1700); }
static void update_history(int& h, int bonus) { h += bonus - h * std::abs(bonus) / HISTORY_MAX; }
static constexpr int LMR_HISTORY_DIVISOR = 8192;

static std::size_t cont_index(int table, int pp, int pt, int piece, int to) {
  return ((((std::size_t(table) * 12 + pp) * 64 + pt) * 12 + piece) * 64) + to;
}

int Search::cont_score(int ply, int piece, int to) const {
  int sum = 0;
  for (int t = 0; t < (params.cont4 ? 3 : 2); ++t) {
    int back = ply - (t == 2 ? 3 : t);  // stack index of the earlier move: ply (1 ply back), ply-1 (2 plies back), table 2: ply-3 (4 plies back)
    if (back >= 1 && stack_piece_[back] != NO_PIECE) sum += cont_[cont_index(t, stack_piece_[back], stack_to_[back], piece, to)];
  }
  return sum;
}

void Search::update_cont(int ply, int piece, int to, int bonus) {
  for (int t = 0; t < (params.cont4 ? 3 : 2); ++t) {
    int back = ply - (t == 2 ? 3 : t);
    if (back < 1 || stack_piece_[back] == NO_PIECE) continue;
    std::int16_t& h = cont_[cont_index(t, stack_piece_[back], stack_to_[back], piece, to)];
    int v = h;
    v += bonus - v * std::abs(bonus) / HISTORY_MAX;
    h = std::int16_t(v);
  }
}

static constexpr int CORR_GRAIN = 256;
static constexpr int CORR_LIMIT = 64 * CORR_GRAIN;  // an entry never corrects by more than 64 cp
static U64 splitmix(U64 z) {
  z += 0x9E3779B97F4A7C15ULL;
  z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
  z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
  return z ^ (z >> 31);
}
static int pawn_index(const Position& p) {
  U64 k = splitmix(p.pieces(WHITE, PAWN)) ^ ((splitmix(p.pieces(BLACK, PAWN) ^ 0xC0FFEEULL) << 17) | 1);
  return int(k >> 40) & (CORR_SIZE - 1);
}
static int nonpawn_index(const Position& p, Color c) {
  U64 k = 0;
  for (int t = KNIGHT; t <= KING; ++t) k ^= splitmix(p.pieces(c, PieceType(t)) + U64(t) * 0x1234567ULL);
  return int(splitmix(k) >> 40) & (CORR_SIZE - 1);
}
static int minor_index(const Position& p) {
  U64 k = splitmix(p.pieces(WHITE, KNIGHT) | (p.pieces(WHITE, BISHOP) << 1)) ^ splitmix(p.pieces(BLACK, KNIGHT) + 0x77ULL) ^ splitmix(p.pieces(BLACK, BISHOP) + 0x99ULL);
  return int(splitmix(k) >> 40) & (CORR_SIZE - 1);
}
static int major_index(const Position& p) {
  U64 k = 0;
  for (int t = ROOK; t <= KING; ++t) k ^= splitmix(p.pieces(WHITE, PieceType(t)) + U64(t) * 0x7654321ULL) + splitmix(p.pieces(BLACK, PieceType(t)) + U64(t) * 0x1357911ULL);
  return int(splitmix(k) >> 40) & (CORR_SIZE - 1);
}
int Search::correction(int ply) const {
  const int mode = params.corr_hist_mode;
  int sum = 0, n = 0;
  if (mode == 0 || mode == 1) {
    sum += corr_pawn_[pos_.side][pawn_index(pos_)];
    ++n;
  }
  if (mode == 0 || mode == 2) {
    sum += corr_nonpawn_[pos_.side][WHITE][nonpawn_index(pos_, WHITE)] +
           corr_nonpawn_[pos_.side][BLACK][nonpawn_index(pos_, BLACK)];
    n += 2;
  }
  const bool has_cont = ply >= 1 && stack_piece_[ply] != NO_PIECE;
  if (mode == 0 && has_cont) {
    sum += corr_cont_[stack_piece_[ply]][stack_to_[ply]];
    ++n;
  } else if (mode == 3 && has_cont) {
    sum += corr_cont_[stack_piece_[ply]][stack_to_[ply]];
    ++n;
  }
  // These optional tables extend only the legacy all-source mode, keeping source-only
  // experiments one-factor and preserving the existing CorrHist=1, CorrHistMode=0 path.
  if (mode == 0 && params.corr_minor) { sum += corr_minor_[pos_.side][minor_index(pos_)]; ++n; }
  if (mode == 0 && params.corr_major) { sum += corr_major_[pos_.side][major_index(pos_)]; ++n; }
  if (mode == 0 && params.corr_cont2 && !corr_cont2_.empty() && ply >= 2 && stack_piece_[ply] != NO_PIECE && stack_piece_[ply - 1] != NO_PIECE) {
    sum += corr_cont2_[cont_index(0, stack_piece_[ply - 1], stack_to_[ply - 1], stack_piece_[ply], stack_to_[ply])];
    ++n;
  }
  return n ? sum / (n * CORR_GRAIN) : 0;
}
std::size_t Search::pawn_history_base() const {
  const std::size_t side = std::size_t(pos_.side);
  const std::size_t pawn_bucket = std::size_t(pawn_index(pos_) & 255);
  return (side * 256 + pawn_bucket) * 6 * 64;
}
std::size_t Search::pawn_history_index(int piece_type, int to) const {
  return pawn_history_base() + std::size_t(piece_type) * 64 + std::size_t(to);
}

void Search::update_correction(int ply, int diff, int depth) {
  const int target = std::clamp(diff, -64, 64) * CORR_GRAIN;
  const int w = std::min(depth + 1, 16);
  auto upd = [&](std::int16_t& e) {
    int v = e + (target - e) * w / 256;
    e = std::int16_t(std::clamp(v, -CORR_LIMIT, CORR_LIMIT));
  };
  const int mode = params.corr_hist_mode;
  if (mode == 0 || mode == 1) upd(corr_pawn_[pos_.side][pawn_index(pos_)]);
  if (mode == 0 || mode == 2) {
    upd(corr_nonpawn_[pos_.side][WHITE][nonpawn_index(pos_, WHITE)]);
    upd(corr_nonpawn_[pos_.side][BLACK][nonpawn_index(pos_, BLACK)]);
  }
  if ((mode == 0 || mode == 3) && ply >= 1 && stack_piece_[ply] != NO_PIECE)
    upd(corr_cont_[stack_piece_[ply]][stack_to_[ply]]);
  if (mode == 0 && params.corr_minor) upd(corr_minor_[pos_.side][minor_index(pos_)]);
  if (mode == 0 && params.corr_major) upd(corr_major_[pos_.side][major_index(pos_)]);
  if (mode == 0 && params.corr_cont2 && !corr_cont2_.empty() && ply >= 2 && stack_piece_[ply] != NO_PIECE && stack_piece_[ply - 1] != NO_PIECE)
    upd(corr_cont2_[cont_index(0, stack_piece_[ply - 1], stack_to_[ply - 1], stack_piece_[ply], stack_to_[ply])]);
}

void Search::score_moves(const MoveList& l, int* scores, int ply, Move pv_move) const {
  // The pawn structure is constant for this move list. Compute its bucket only if a quiet move actually needs it.
  std::size_t pawn_base = 0;
  bool pawn_base_ready = false;
  for (int i = 0; i < l.n; ++i) {
    Move m = l.m[i];
    int s;
    if (m == pv_move) s = 1 << 30;
    else if (m.is_capture()) {
      int victim = m.flags() == EP_CAPTURE ? PAWN : type_of(pos_.piece_on(m.to()));
      int attacker = type_of(pos_.piece_on(m.from()));
      const int mvv_score = PIECE_VALUE[victim] * 16 - PIECE_VALUE[attacker] / 16 +
                            (m.is_promo() ? PIECE_VALUE[m.promo_type()] : 0);
      const int history_bonus = params.capt_hist ? capt_hist_[pos_.piece_on(m.from())][m.to()][victim] / 8 : 0;
      const bool losing_see = params.bad_capt_order && !m.is_promo() && !see_ge(pos_, m, 0);
      s = detail::capture_order_score(mvv_score, history_bonus, losing_see, params.bad_capt_order);
    } else if (m.is_promo()) s = (1 << 23) + PIECE_VALUE[m.promo_type()];
    else if (m == killers_[ply][0]) s = (1 << 22);
    else if (m == killers_[ply][1]) s = (1 << 22) - 1;
    else {
      s = history_[pos_.side][m.from()][m.to()];
      if (params.cont_hist) s += cont_score(ply, pos_.piece_on(m.from()), m.to());
      if (params.low_ply_hist && ply < 2 && !low_ply_history_.empty()) {
        const std::size_t idx = (((std::size_t(ply) * 2 + std::size_t(pos_.side)) * 64 + m.from()) * 64) + m.to();
        s += low_ply_history_[idx];
      }
      if (params.pawn_hist && !pawn_history_.empty()) {
        if (!pawn_base_ready) {
          pawn_base = pawn_history_base();
          pawn_base_ready = true;
        }
        s += pawn_history_[pawn_base + std::size_t(type_of(pos_.piece_on(m.from()))) * 64 + std::size_t(m.to())] * params.pawn_hist_weight / 4;
      }
    }
    scores[i] = s;
  }
}

// LMR reduction in plies by depth and move number: base + ln(depth) * ln(moveNumber) / div (defaults 0.75 and 2.25)
void Search::apply_params() {
  const bool cont_active = params.cont_hist != 0;
  const std::size_t cont_tables = params.cont4 ? 3 : 2;
  const std::size_t cont_entries = cont_tables * 12 * 64 * 12 * 64;
  if (cont_active && cont_.size() != cont_entries)
    cont_.assign(cont_entries, 0);  // a table-count change starts a clean history
  else if (!cont_active && !cont_.empty())
    std::vector<std::int16_t>().swap(cont_);
  if (!params.low_ply_hist && !low_ply_history_.empty())
    std::vector<std::int16_t>().swap(low_ply_history_);
  if (!params.pawn_hist && !pawn_history_.empty())
    std::vector<std::int16_t>().swap(pawn_history_);
  const bool corr_cont2_active = params.corr_hist && params.corr_hist_mode == 0 && params.corr_cont2;
  if (corr_cont2_active && corr_cont2_.empty()) corr_cont2_.assign(12 * 64 * 12 * 64, 0);
  else if (!corr_cont2_active && !corr_cont2_.empty()) std::vector<std::int16_t>().swap(corr_cont2_);
  if (params.low_ply_hist && low_ply_history_.empty()) low_ply_history_.assign(2 * 2 * 64 * 64, 0);
  if (params.pawn_hist && pawn_history_.empty()) pawn_history_.assign(2 * 256 * 6 * 64, 0);
  const double base = params.lmr_base / 100.0, div = params.lmr_div / 100.0;
  for (int d = 0; d < 64; ++d)
    for (int m = 0; m < 64; ++m)
      lmr_[d][m] = (d == 0 || m == 0) ? 0 : int(base + std::log(double(d)) * std::log(double(m)) / div);
  for (int d = 0; d < 64; ++d)
    for (int m = 0; m < 64; ++m)
      lmr16_[d][m] = (d == 0 || m == 0) ? 0 : int(16.0 * (base + std::log(double(d)) * std::log(double(m)) / div));
}

// With BadCaptOrder disabled, the score bands are ordered TT/PV > captures >
// non-capture promotions > killers > ordinary quiet-history scores. Stable partition
// keeps original order within the prefix and tail, preserving tie behavior.
static bool staged_priority(Move m, Move first, Move killer0, Move killer1) {
  // Captures also have a guaranteed score band above quiet history, promotions and killers.
  // Include all high-band moves in the prefix; quiet scores were captured at node entry.
  return m == first || m.is_capture() || m.is_promo() || (m == killer0 || m == killer1);
}

// Stable partition preserves original order within the known higher-score prefix
// and lower-score tail. Scores are already materialized, so history updates in searched
// children cannot change the queued order.
static void partition_staged(MoveList& l, int* scores, Move first, Move killer0, Move killer1) {
  MoveList ordered;
  int ordered_scores[256];
  int out = 0;
  for (int pass = 0; pass < 2; ++pass) {
    for (int i = 0; i < l.n; ++i) {
      const bool priority = staged_priority(l.m[i], first, killer0, killer1);
      if (priority != (pass == 0)) continue;
      ordered.add(l.m[i]);
      ordered_scores[out++] = scores[i];
    }
  }
  l = ordered;
  std::copy(ordered_scores, ordered_scores + out, scores);
}

// Selection step restricted to [i, end); while the guaranteed high-score prefix remains,
// comparisons against the lower-score tail are unnecessary. Afterward callers use l.n.
static void pick(MoveList& l, int* scores, int i, int end) {
  int best = i;
  for (int j = i + 1; j < end; ++j)
    if (scores[j] > scores[best]) best = j;
  std::swap(l.m[i], l.m[best]);
  std::swap(scores[i], scores[best]);
}

// N6 correctness switches (compile time, all ON by default; the acceptance chain builds ablation variants with -DN6_NO_xxx to measure each one).
#ifdef N6_NO_QCHECK
static constexpr bool kQCheck = false;
#else
static constexpr bool kQCheck = true;
#endif
#ifdef N6_NO_MAINCHECK
static constexpr bool kMainCheck = false;
#else
static constexpr bool kMainCheck = true;
#endif
#ifdef N6_NO_RULE50
static constexpr bool kRule50 = false;
#else
static constexpr bool kRule50 = true;
#endif
#ifdef N6_NO_ROOTHM
static constexpr bool kRootHm = false;
#else
static constexpr bool kRootHm = true;
#endif

int Search::qsearch(int alpha, int beta, int ply, int known_check) {
  ++nodes_;
  check_limits();
  if (stop) return 0;
  seldepth_ = std::max(seldepth_, ply);
  // Same draw rules as the main search: repetitions can arise through check evasions, and
  // the horizon node itself may be a 50-move draw (negamax hands over before checking it).
  if (is_repetition() || pos_.insufficient_material()) return 0;
  bool in_check = known_check < 0 ? pos_.in_check() : known_check != 0;
  if (ply >= MAX_PLY) {
    // At the safety horizon preserve terminal precedence: mate/stalemate first,
    // then Rule 50, then a bounded non-terminal evaluation.
    if (!has_legal_move(pos_, in_check)) return in_check ? -VALUE_MATE + ply : 0;
    if (pos_.halfmove >= 100) return 0;
    return in_check ? 0 : ev_.evaluate(pos_);
  }

  MoveList all;
  if (in_check) {
    generate_legal(pos_, all, in_check);
    if (all.n == 0) return -VALUE_MATE + ply;
  } else if (!(params.qstale_lazy && pos_.has_non_pawn_material(pos_.side)) && !has_legal_move(pos_, in_check)) return 0;
  if (pos_.halfmove >= 100) return 0;  // 50-move rule (checked after mate, which takes precedence)

  TTEntry e;
  Move tt_move;
  if (tt.probe(pos_.key(), std::uint8_t(pos_.halfmove), e)) {
    tt_move = e.tt_move();
    int ts = score_from_tt(e.score, ply);
    if ((pos_.halfmove == 0 || std::abs(ts) < VALUE_MATE_BOUND) &&
        (e.bound == BOUND_EXACT || (e.bound == BOUND_LOWER && ts >= beta) || (e.bound == BOUND_UPPER && ts <= alpha)))
      return ts;
  }
  const int orig_alpha = alpha;
  Move best_move;

  int best = -VALUE_INF;
  if (!in_check) {
    best = ev_.evaluate(pos_);  // stand pat
    if (best >= beta) return best;
    alpha = std::max(alpha, best);
  }
  if (!in_check) generate_legal_tactical(pos_, all, in_check);
  // In check every evasion is searched; otherwise only captures and promotions.
  MoveList l;
  // N6: a capture that gives check can mate (static exchange ignores check evasion: after Nxe3+ with a discovered check the "recapture" is illegal),
  // so checking captures are never pruned by SEE or delta pruning. Evaluated lazily, only for captures that would otherwise be pruned.
  // N6 (narrowed after measurement: exempting every checking capture cost +21 % nodes): only a capture that is checkmate is exempt.
  auto gives_mate = [&](Move m) { if(!pos_.gives_check(m))return false; Undo cu; pos_.make(m, cu); const bool c = !has_legal_move(pos_, 1); pos_.unmake(m, cu); return c; };
  for (Move m : all) {
    if (in_check || m.is_promo()) { l.add(m); continue; }
    // Captures that lose material by static exchange are not worth searching at the horizon.
    if (m.is_capture() && (see_ge(pos_, m, 0) || (kQCheck && gives_mate(m)))) {
      // Delta pruning (QDelta): even winning the victim plus a margin cannot lift the stand-pat score to alpha. Not in check, not for
      // promotions (already kept above), and never in endgames (a side without pieces: zugzwang/pawn races need every capture).
      if (params.qdelta && !in_check && pos_.has_non_pawn_material(WHITE) && pos_.has_non_pawn_material(BLACK)) {
        const int p = pos_.piece_on(m.to());
        const int victim = p == NO_PIECE ? PIECE_VALUE[PAWN] : PIECE_VALUE[type_of(p)];  // en passant: empty target square
        if (best + victim + params.qdelta_margin <= alpha && !(kQCheck && gives_mate(m))) continue;
      }
      l.add(m);
    }
  }
  int scores[256];
  const bool staged = params.staged_picker && params.bad_capt_order == 0;
  // QSearch check evasions use the same entry-time History snapshot as the eager path.
  score_moves(l, scores, ply, tt_move);
  int known_scores = 0;
  if (staged) for (int i = 0; i < l.n; ++i)
    if (staged_priority(l.m[i], tt_move, killers_[ply][0], killers_[ply][1])) ++known_scores;
  if (staged && known_scores > 0 && known_scores < l.n) {
    int prefix_min = 0, tail_max = 0;
    bool have_prefix = false, have_tail = false;
    for (int q = 0; q < l.n; ++q) {
      if (staged_priority(l.m[q], tt_move, killers_[ply][0], killers_[ply][1])) {
        if (!have_prefix || scores[q] < prefix_min) prefix_min = scores[q];
        have_prefix = true;
      } else {
        if (!have_tail || scores[q] > tail_max) tail_max = scores[q];
        have_tail = true;
      }
    }
    if (!have_prefix || !have_tail || !detail::staged_prefix_strictly_dominates(prefix_min, tail_max))
      known_scores = 0;
    else
      partition_staged(l, scores, tt_move, killers_[ply][0], killers_[ply][1]);
  }
  for (int i = 0; i < l.n; ++i) {
    if (staged && known_scores > 0) {
      staged_picker_comparisons_avoided_ += std::uint64_t(l.n - i - known_scores);
      pick(l, scores, i, i + known_scores);
      --known_scores;
    } else pick(l, scores, i, l.n);
    Undo u;
    if (params.cont_hist) {
      // Check evasions in the child can include quiet moves scored from this context.
      stack_piece_[ply + 1] = pos_.piece_on(l.m[i].from());
      stack_to_[ply + 1] = l.m[i].to();
    }
    ev_.push(pos_, l.m[i]);
    pos_.make(l.m[i], u);
    keys_.push_back(pos_.key());
    int s = -qsearch(-beta, -alpha, ply + 1);
    keys_.pop_back();
    pos_.unmake(l.m[i], u);
    ev_.pop();
    if (stop) return 0;
    if (s > best) {
      best = s;
      if (s > alpha) {
        alpha = s;
        best_move = l.m[i];
        if (s >= beta) break;
      }
    }
  }
  Bound b = best >= beta ? BOUND_LOWER : best > orig_alpha ? BOUND_EXACT : BOUND_UPPER;
  tt.store(pos_.key(), std::uint8_t(pos_.halfmove), best_move, score_to_tt(best, ply), 0, b);
  return best;
}

// LazyLegal is not part of the v5 line (its movegen already skips redundant work); the ported S3-S5 code keeps the eager path.
static constexpr bool lazy = false;
static int count_legal_up_to(const Position&, const MoveList& l, int) { return l.n; }
static bool move_is_legal(const Position&, Move) { return true; }

bool Search::gives_check(Move m) const {
  return pos_.gives_check(m);
}

// --- Threat awareness (N5.1): square geometry only, evaluated lazily when a threat is confirmed and a Threat* option is on ---
static bool aligned_step(int a, int b, int& step) {
  const int df = (b % 8) - (a % 8), dr = (b / 8) - (a / 8);
  if (df == 0 && dr == 0) return false;
  if (df != 0 && dr != 0 && std::abs(df) != std::abs(dr)) return false;
  step = ((dr > 0) - (dr < 0)) * 8 + ((df > 0) - (df < 0));
  return true;
}
static bool path_clear(int a, int b, U64 occ) {  // squares strictly between a and b are empty
  int step; if (!aligned_step(a, b, step)) return false;
  for (int s = a + step; s != b; s += step) if (occ & (U64(1) << s)) return false;
  return true;
}
static bool piece_attacks(int pt, Color c, int from, int to, U64 occ) {
  const int df = std::abs((to % 8) - (from % 8)), dr = (to / 8) - (from / 8), adr = std::abs(dr);
  switch (pt) {
    case PAWN: return df == 1 && dr == (c == WHITE ? 1 : -1);
    case KNIGHT: return (df == 1 && adr == 2) || (df == 2 && adr == 1);
    case KING: return std::max(df, adr) == 1;
    case BISHOP: return df == adr && df > 0 && path_clear(from, to, occ);
    case ROOK: return (df == 0) != (adr == 0) && path_clear(from, to, occ);
    case QUEEN: return ((df == adr && df > 0) || ((df == 0) != (adr == 0))) && path_clear(from, to, occ);
  }
  return false;
}

// A quiet move addresses the confirmed threat (opponent capture tf->tsq) when it moves the threatened piece away, blocks a slider's line, or newly defends the threatened square.
bool Search::addresses_threat(Move m, int ply) const {
  const int tf = threat_from_[ply], tsq = threat_to_[ply];
  if (tsq < 0 || m.is_capture() || m.is_promo()) return false;
  if (m.from() == tsq) return true;
  const int ap = type_of(pos_.piece_on(tf));
  if ((ap == BISHOP || ap == ROOK || ap == QUEEN) && m.to() != tf) {
    int step;
    if (aligned_step(tf, tsq, step)) for (int s = tf + step; s != tsq; s += step) if (s == m.to()) return true;
  }
  if (!pos_.attacked(tsq, pos_.side)) {
    const int pt = type_of(pos_.piece_on(m.from()));
    const U64 occ2 = (pos_.occupied() & ~(U64(1) << m.from())) | (U64(1) << m.to());
    if (pt != KING && piece_attacks(pt, pos_.side, m.to(), tsq, occ2)) return true;
  }
  return false;
}

int Search::negamax(int depth, int alpha, int beta, int ply, int known_check, bool excluded_line) {
  // checkmate test for a move that SEE would prune (make/unmake, no position copy); a mating move is never pruned.
  auto cheap_gives_mate = [&](Move cm) { if(!pos_.gives_check(cm))return false; Undo cu; pos_.make(cm, cu); const bool c = !has_legal_move(pos_, 1); pos_.unmake(cm, cu); return c; };
  pv_len_[ply] = ply;
  if (ply > 0) {
    if (is_repetition() || pos_.insufficient_material()) return 0;
    // Mate distance pruning keeps mate scores honest and cheap.
    alpha = std::max(alpha, -VALUE_MATE + ply);
    beta = std::min(beta, VALUE_MATE - ply - 1);
    if (alpha >= beta) return alpha;
  }
  bool in_check = known_check < 0 ? pos_.in_check() : known_check != 0;
  if (in_check && ply < MAX_PLY / 2) ++depth;  // check extension (bounded)
  if (depth <= 0) return qsearch(alpha, beta, ply, in_check);
  ++nodes_;
  check_limits();
  if (stop) return 0;
  seldepth_ = std::max(seldepth_, ply);
  if (ply >= MAX_PLY) {
    // Do not turn a terminal position into an evaluation/draw merely because
    // the recursion guard was reached. Mate precedes Rule 50; stalemate is draw.
    if (!has_legal_move(pos_, in_check)) return in_check ? -VALUE_MATE + ply : 0;
    if (pos_.halfmove >= 100) return 0;
    return in_check ? 0 : ev_.evaluate(pos_);
  }

  // The full move list is not needed for a hash or reverse-futility cutoff.
  // Keep terminal precedence explicit: a hash entry or static score may not
  // override mate or stalemate, and mate comes before the 50-move draw.
  // N6: never at the root - with halfmove >= 100 the root search returned 0 at once without a PV and the engine played the first generated move.
  if ((!kRootHm || ply > 0) && pos_.halfmove >= 100)
    return in_check && !has_legal_move(pos_, in_check) ? -VALUE_MATE + ply : 0;
  const bool root_restricted = ply == 0 && !limits_.searchmoves.empty();

  // PV nodes (open window) take no hash cutoffs, so the principal variation stays intact.
  const bool pv_node = beta - alpha > 1;
  TTEntry e;
  Move tt_move;
  const bool has_excl = !(excluded_[ply] == Move());
  bool tt_hit = false;
  int tt_score = 0;
  if (tt.probe(pos_.key(), std::uint8_t(pos_.halfmove), e)) {
    tt_hit = true;
    tt_move = e.tt_move();
    int ts = score_from_tt(e.score, ply);
    tt_score = ts;
    if (!params.diag_no_ttcut && !has_excl && !pv_node && e.depth >= depth && tt_mate_usable(e.score, pos_.halfmove) &&
        (e.bound == BOUND_EXACT || (e.bound == BOUND_LOWER && ts >= beta) || (e.bound == BOUND_UPPER && ts <= alpha)))
      return (params.lite_legal || has_legal_move(pos_, in_check)) ? ts : in_check ? -VALUE_MATE + ply : 0;
  }
  if (params.iir && depth >= 4 && tt_move == Move()) --depth;  // IIR: without a hash move this node's ordering is poor, search it a ply shallower
  const int orig_alpha = alpha;
  threat_to_[ply] = -1;
  Move best_move;

  // Static evaluation, computed once per node (not meaningful in check).
  // Pawn endings are exact-calculation territory (zugzwang, opposition): no learned correction there.
  const bool corr_ok = params.corr_hist && pos_.has_non_pawn_material(WHITE) && pos_.has_non_pawn_material(BLACK);
  const int raw_eval = in_check ? -VALUE_INF : ev_.evaluate(pos_);
  const int base_eval = in_check ? -VALUE_INF : raw_eval + (corr_ok ? correction(ply) : 0);
  stack_eval_[ply] = base_eval;  // eval history (improving, hindsight) is unaffected by TTEval
  // TTEval: a non-mate hash score whose bound points beyond the static eval is a better node-value estimate; used for pruning decisions only.
  int static_eval = base_eval;
  if (params.tt_eval && tt_hit && !in_check && !has_excl && std::abs(tt_score) < VALUE_MATE_BOUND &&
      (params.tt_eval < 2 || e.depth >= depth - 2) &&  // TTEval=2: only entries searched to within 2 plies of this node's depth
      (e.bound == BOUND_EXACT || (e.bound == BOUND_LOWER && tt_score > base_eval) || (e.bound == BOUND_UPPER && tt_score < base_eval)))
    static_eval = tt_score;
  if (params.hindsight && !in_check && ply >= 1 && depth >= 2 && prior_red_[ply] >= 2 && stack_eval_[ply - 1] > -VALUE_INF &&
      base_eval + stack_eval_[ply - 1] > params.hind_margin)
    --depth;  // hindsight: the reduced move left its mover clearly worse off by static evaluation (sum of both sides' evaluations above the margin): the reduction was justified, reduce one ply more
  // ImprovingFallback: if the node two plies back was in check (no static eval), compare with the node four plies back.
  const int prev_eval = ply < 2 ? -VALUE_INF : (params.improving_fallback && ply >= 4 && stack_eval_[ply - 2] == -VALUE_INF) ? stack_eval_[ply - 4] : stack_eval_[ply - 2];
  const bool improving = !in_check && prev_eval > -VALUE_INF && base_eval > prev_eval;

  // Compute king pressure lazily, only in a position where a pruning rule
  // would otherwise cut. Never use as an evaluation or a move prohibition.
  int king_pressure_cache = -1;
  // Returns the number of king-ring squares attacked by the opponent, capped at 3, 0 unless the opponent still has a queen or rook.
  // Option 1 (binary): any count >= 2 disables RFP, null move and quiet futility. Option 2 (graded): count 2 only widens the RFP/futility margins by 50 %,
  // count >= 3 disables them. Computed lazily, cached per node, early exit; no position copies.
  auto king_pressure = [&]() -> int {
    if (!params.guard_king_pressure) return 0;
    if (king_pressure_cache >= 0) return king_pressure_cache;
    const Color them = ~pos_.side;
    const int k = pos_.king_sq(pos_.side), f = k % 8, rank = k / 8;
    int attacked = 0;
    if (pos_.pieces(them, QUEEN) || pos_.pieces(them, ROOK)) {
      const int cap = params.guard_king_pressure == 2 ? 3 : 2;
      for (int dr = -1; dr <= 1 && attacked < cap; ++dr) for (int df = -1; df <= 1 && attacked < cap; ++df) {
        if ((!df && !dr) || f+df < 0 || f+df >= 8 || rank+dr < 0 || rank+dr >= 8) continue;
        if (pos_.attacked((rank+dr)*8+f+df, them)) ++attacked;
      }
    }
    king_pressure_cache = attacked >= 2 ? attacked : 0;
    return king_pressure_cache;
  };
  // Hard guard (no pruning) vs soft guard (wider margin) per mode.
  auto kp_block = [&]() { const int p = king_pressure(); return params.guard_king_pressure == 2 ? p >= 3 : p >= 2; };
  auto kp_margin_pct = [&]() { return (params.guard_king_pressure == 2 && king_pressure() == 2) ? 150 : 100; };

  // Reverse futility pruning: at shallow depth in a non-PV node, a position whose static
  // evaluation exceeds beta by a depth-scaled margin is assumed to hold beta without searching.
  // Never in check, never near mate scores (a pruned node must not hide a forced mate).
  const int RFP_MAX_DEPTH = params.rfp_max_depth, RFP_MARGIN = params.rfp_margin;
  const int rfp_d = depth - ((params.rfp_improving && improving) ? 1 : 0);  // RFPImp: smaller margin at improving nodes
  if (!has_excl && !pv_node && !in_check && ply > 0 && depth <= RFP_MAX_DEPTH && std::abs(beta) < VALUE_MATE_BOUND &&
      (!kRule50 || pos_.halfmove + depth + 2 < 100) &&  // N6: near the 50-move boundary a static bound is invalid (any non-zeroing move draws)
      static_eval - RFP_MARGIN * rfp_d >= beta && !kp_block() && (params.guard_king_pressure != 2 || static_eval - RFP_MARGIN * depth * kp_margin_pct() / 100 >= beta))
    return (params.lite_legal || has_legal_move(pos_, in_check)) ? static_eval - RFP_MARGIN * rfp_d : 0;

  MoveList l;
  generate_legal(pos_, l, in_check);
  if (l.n == 0) return in_check ? -VALUE_MATE + ply : 0;  // checkmate or stalemate
  if (ply == 0 && !limits_.searchmoves.empty()) {
    MoveList f;
    for (Move m : l)
      if (std::find(limits_.searchmoves.begin(), limits_.searchmoves.end(), m) != limits_.searchmoves.end()) f.add(m);
    if (f.n) l = f;
  }


  // Razoring: hopeless at the horizon -> confirm with quiescence search.
  if (params.razor && !has_excl && !pv_node && !in_check && ply > 0 && depth <= 2 && std::abs(alpha) < VALUE_MATE_BOUND &&
      static_eval + params.razor_margin * depth <= alpha) {
    const int q = qsearch(alpha, alpha + 1, ply);
    if (stop) return 0;
    if (q <= alpha) return q;
  }

  // Null-move pruning: if passing still leaves us >= beta, a real move almost surely does
  // too. Zugzwang protection: never with only king and pawns or with very few legal moves
  // (blocked positions where every move hurts), never twice in a row, and from depth 10 a
  // cutoff must be confirmed by a reduced search without null moves.
  constexpr int NMP_MIN_MOVES = 4;
  if (!params.diag_no_nmp && !has_excl && !pv_node && !in_check && ply > 0 && depth >= params.nmp_min_depth && !after_null_[ply] && ply >= nmp_min_ply_ &&
      (!kRule50 || pos_.halfmove + depth + 2 < 100) &&  // N6: make_null resets the halfmove clock, so the null subtree is counterfactual near the draw boundary
      std::abs(beta) < VALUE_MATE_BOUND && (lazy ? count_legal_up_to(pos_, l, NMP_MIN_MOVES) >= NMP_MIN_MOVES : l.n >= NMP_MIN_MOVES) && pos_.has_non_pawn_material(pos_.side) &&
      static_eval >= beta && !kp_block()) {
    int R = params.nmp_base + depth / params.nmp_div + (params.nmp_eval_r > 0 ? std::min((static_eval - beta) / params.nmp_eval_r, 3) : 0);
    Undo u;
    ev_.push_null();
    pos_.make_null(u);
    keys_.push_back(pos_.key());
    stack_piece_[ply + 1] = NO_PIECE;
    after_null_[ply + 1] = true;
    int s = -negamax(depth - 1 - R, -beta, -beta + 1, ply + 1, -1, excluded_line || has_excl);
    after_null_[ply + 1] = false;
    if ((params.threat_futility || params.threat_lmr || params.threat_ordering) && !stop && s < beta && std::abs(s) < VALUE_MATE_BOUND) {
      // Confirmed threat: the null-move child failed high with a SEE-winning capture as its hash move (pos_ is the null position here, side = the threatening side).
      TTEntry te;
      if (tt.probe(pos_.key(), std::uint8_t(pos_.halfmove), te) && te.bound != BOUND_UPPER && te.depth >= depth - 1 - R) {
        const Move tm = te.tt_move();
        if (!(tm == Move()) && tm.is_capture() && !tm.is_promo() && tm.flags() != EP_CAPTURE && pos_.piece_on(tm.from()) != NO_PIECE &&
            color_of(pos_.piece_on(tm.from())) == pos_.side && pos_.piece_on(tm.to()) != NO_PIECE && color_of(pos_.piece_on(tm.to())) != pos_.side &&
            see_ge(pos_, tm, 1)) {
          threat_from_[ply] = tm.from(); threat_to_[ply] = tm.to();
        }
      }
    }
    keys_.pop_back();
    pos_.unmake_null(u);
    ev_.pop();
    if (stop) return 0;
    if (s >= beta) {
      if (s >= VALUE_MATE_BOUND) s = beta;  // a mate found after passing is not proven
      if (depth < 10) return s;
      int saved = nmp_min_ply_;
      nmp_min_ply_ = ply + 3 * (depth - R) / 4;
      int v = negamax(depth - R, beta - 1, beta, ply, -1, excluded_line || has_excl);
      nmp_min_ply_ = saved;
      if (stop) return 0;
      if (v >= beta) return s;
    }
  }

  // ProbCut: a capture that survives a qsearch and a reduced search above beta + margin is assumed to refute the node.
  if (params.probcut && !has_excl && !pv_node && !in_check && ply > 0 && depth >= 5 && std::abs(beta) < VALUE_MATE_BOUND) {
    const int pcbeta = beta + params.pc_margin;
    if (!detail::probcut_tt_suppresses(tt_hit, e.depth, depth, static_cast<Bound>(e.bound), tt_score, pcbeta)) {
      for (int i = 0; i < l.n; ++i) {
        const Move m = l.m[i];
        if (!m.is_capture() || m.is_promo() || !see_ge(pos_, m, pcbeta - static_eval)) continue;
        stack_piece_[ply + 1] = pos_.piece_on(m.from());
        stack_to_[ply + 1] = m.to();
        if (lazy && !move_is_legal(pos_, m)) continue;
        Undo u;
        ev_.push(pos_, m);
        pos_.make(m, u);
        keys_.push_back(pos_.key());
        int v = -qsearch(-pcbeta, -pcbeta + 1, ply + 1);
        if (v >= pcbeta && !stop) v = -negamax(depth - 4, -pcbeta, -pcbeta + 1, ply + 1, -1, excluded_line || has_excl);
        keys_.pop_back();
        pos_.unmake(m, u);
        ev_.pop();
        if (stop) return 0;
        if (v >= pcbeta) return v;
      }
    }
  }

  // Ordering: hash move, else (at the root) the previous iteration's best move.
  Move first = !(tt_move == Move()) ? tt_move : ply == 0 ? root_pv_move_ : Move();
  int scores[256];
  const bool staged = params.staged_picker && params.bad_capt_order == 0;
  // Score at node entry exactly as the eager baseline does. Deferring quiet scores
  // until after searched moves is not parity-safe because descendants update History.
  score_moves(l, scores, ply, first);
  // Apply every ordering adjustment before proving that the staged prefix dominates
  // the tail. Otherwise a threat bonus can create a cross-boundary tie after the
  // proof, changing the baseline swap-selection order.
  if (params.threat_ordering && threat_to_[ply] >= 0)
    for (int q = 0; q < l.n; ++q) if (!(l.m[q] == first) && addresses_threat(l.m[q], ply)) scores[q] += 4096;

  int known_scores = 0;
  if (staged) for (int q = 0; q < l.n; ++q)
    if (staged_priority(l.m[q], first, killers_[ply][0], killers_[ply][1])) ++known_scores;
  if (staged && known_scores > 0 && known_scores < l.n) {
    int prefix_min = 0, tail_max = 0;
    bool have_prefix = false, have_tail = false;
    for (int q = 0; q < l.n; ++q) {
      if (staged_priority(l.m[q], first, killers_[ply][0], killers_[ply][1])) {
        if (!have_prefix || scores[q] < prefix_min) prefix_min = scores[q];
        have_prefix = true;
      } else {
        if (!have_tail || scores[q] > tail_max) tail_max = scores[q];
        have_tail = true;
      }
    }
    // A cross-boundary tie (or overlap) can change the original swap-selection order.
    // Fall back to the untouched full-range picker for this node.
    if (!have_prefix || !have_tail || !detail::staged_prefix_strictly_dominates(prefix_min, tail_max))
      known_scores = 0;
    else
      partition_staged(l, scores, first, killers_[ply][0], killers_[ply][1]);
  }
  int best = -VALUE_INF;
  Move searched_best;  // A fail-low can have a best capture without an alpha raise.
  Move tried_caps[32];
  int n_caps = 0;
  Move tried_quiets[64];  // quiet moves searched at this node, for the history malus on a cutoff
  int n_tried = 0;
  int legal_seen = 0;
  const bool trace_root = ply == 0 && params.diag_root_trace && bool(trace_info_);
  for (int j = 0; j < l.n; ++j) {
    if (staged && known_scores > 0) {
      // The score-band prefix strictly dominates the tail. Compare only within that
      // prefix until it is exhausted; then resume the original full-tail selection.
      staged_picker_comparisons_avoided_ += std::uint64_t(l.n - j - known_scores);
      pick(l, scores, j, j + known_scores);
      --known_scores;
    } else pick(l, scores, j, l.n);
    Move m = l.m[j];
    if (lazy && !(has_excl && m == excluded_[ply]) && !move_is_legal(pos_, m)) continue;
    if (has_excl && m == excluded_[ply]) continue;
    const int i = legal_seen++;  // The first alternative gets the full window.
    int move_alpha = 0, move_beta = 0, picker_score = 0;
    if (trace_root) {
      move_alpha = alpha;
      move_beta = beta;
      picker_score = scores[j];  // after selection and optional threat-order bonus
    }
    bool quiet = !m.is_capture() && !m.is_promo();
    bool killer = m == killers_[ply][0] || m == killers_[ply][1];
    const bool threat_move = threat_to_[ply] >= 0 && quiet && (params.threat_futility || params.threat_lmr) && addresses_threat(m, ply);
    const int moved = pos_.piece_on(m.from());
    // Shallow-depth move pruning (S3): only after a move has been searched and never near a mate score; the first move is never pruned.
    if (i > 0 && !pv_node && !in_check && depth <= 6 && best > -VALUE_MATE_BOUND && !m.is_promo()) {
      if (quiet && !killer) {
        if (params.lmp && i >= (3 + depth * depth) / (improving ? 1 : 2)) { continue; }
        // A checking move may mate (or win by force) however bad the static evaluation is: it is never futility-pruned (FUTILITY-CHECK-001).
        if (params.futility && std::abs(alpha) < VALUE_MATE_BOUND && std::abs(beta) < VALUE_MATE_BOUND &&
            static_eval + params.fut_margin * (params.fut_lmr ? std::max(1, depth - lmr_[std::min(depth, 63)][std::min(i, 63)]) : depth) * kp_margin_pct() / 100 <= alpha && !kp_block() && !(params.threat_futility && threat_move) && !gives_check(m)) { continue; }
        if (params.hist_prune && depth <= 4 &&
            history_[pos_.side][m.from()][m.to()] + (params.cont_hist ? cont_score(ply, moved, m.to()) : 0) < -params.hist_prune_margin * depth) { continue; }
      }
      // N6: a checking move is never SEE-pruned (static exchange cannot see that the recapture is illegal when the move gives check or mates).
      if (params.see_prune && !see_ge(pos_, m, quiet ? -params.see_q * depth : -params.see_c * depth) && !(kMainCheck && cheap_gives_mate(m))) continue;
    }
    const int hist_score = quiet ? history_[pos_.side][m.from()][m.to()] + (params.cont_hist ? cont_score(ply, moved, m.to()) : 0) : 0;
    // Singular extension: if every alternative to the hash move fails well below its score, the hash move is "singular" and is searched deeper.
    int ext = 0;
    if (params.singular && l.n > 1 && ply > 0 && !has_excl && depth >= params.se_depth && tt_hit && m == tt_move && e.depth >= depth - 3 &&
        e.bound != BOUND_UPPER && std::abs(tt_score) < VALUE_MATE_BOUND) {
      const int sbeta = tt_score - params.se_margin * depth;
      excluded_[ply] = m;
      const int sv_f = threat_from_[ply], sv_t = threat_to_[ply];
      const int v = negamax((depth - 1) / 2, sbeta - 1, sbeta, ply, -1, true);
      threat_from_[ply] = sv_f; threat_to_[ply] = sv_t;
      excluded_[ply] = Move();
      if (stop) return 0;
      if (v < sbeta) ext = 1;
      else if (sbeta >= beta) return sbeta;  // multi-cut: even without the hash move the node fails high
    }
    stack_piece_[ply + 1] = moved;
    stack_to_[ply + 1] = m.to();
    Undo u;
    ev_.push(pos_, m);
    pos_.make(m, u);
    keys_.push_back(pos_.key());
    const std::uint64_t nodes_before_move = nodes_;
    bool gives_check = pos_.in_check();
    // Late move reductions: late quiet moves (well ordered after hash move, captures and
    // killers) are first searched at reduced depth; tactical moves are never reduced.
    int r = 0;
    if (depth >= 3 && i >= (pv_node ? 3 : 2) && quiet && !killer && !in_check && !gives_check) {
      if (params.lmr_frac) {
        int r16 = lmr16_[std::min(depth, 63)][std::min(i, 63)] - (pv_node ? 16 : 0);
        if (params.lmr_hist) r16 -= std::clamp(hist_score * 16 / LMR_HISTORY_DIVISOR, -32, 32);
        if (params.lmr_adapt) r16 += improving ? -16 : 16;
        if (params.lmr_cut && !pv_node && cutnode_[ply]) r16 += 16;
        r = std::clamp((r16 + 8) >> 4, 0, depth - 2);
      } else {
        r = lmr_[std::min(depth, 63)][std::min(i, 63)] - (pv_node ? 1 : 0);
        if (params.lmr_hist) r -= std::clamp(hist_score / LMR_HISTORY_DIVISOR, -2, 2);
        if (params.lmr_adapt) r += improving ? -1 : 1;
        if (params.lmr_cut && !pv_node && cutnode_[ply]) r += 1;
        r = std::clamp(r, 0, depth - 2);
      }
    }
    // Apply shared post-calculation modifiers once, after either integer or fractional LMR.
    r = detail::finalize_lmr_reduction(r, params.threat_lmr, threat_move,
                                       params.guard_root_lmr, ply == 0, params.diag_no_lmr);
    // Principal variation search: the first move gets the full window; later moves are
    // only proven worse with a null window and re-searched if they unexpectedly beat alpha.
    cutnode_[ply + 1] = pv_node ? false : !cutnode_[ply];
    int s;
    int first_search_depth = trace_root ? depth - 1 - r + ext : 0;
    int final_search_depth = first_search_depth;
    int re_searches = 0;
    if (i == 0) {
      if (trace_root) first_search_depth = final_search_depth = depth - 1 + ext;
      s = -negamax(depth - 1 + ext, -beta, -alpha, ply + 1, gives_check, excluded_line || has_excl);
    } else {
      prior_red_[ply + 1] = r;
      s = -negamax(depth - 1 - r + ext, -alpha - 1, -alpha, ply + 1, gives_check, excluded_line || has_excl);
      prior_red_[ply + 1] = 0;
      int confirm_depth = depth - 1 + ext;
      if (s > alpha && r > 0 && !stop) {
        // Only ordinary late quiet moves with a meaningful initial reduction.
        // Never change root, checks, singular extensions, low-material or near-mate searches.
        if (params.post_lmr && ply > 0 && !has_excl && !pv_node && depth >= 5 && r >= 2 &&
            ext == 0 && quiet && !in_check && !gives_check && std::abs(s) < VALUE_MATE_BOUND &&
            std::abs(alpha) < VALUE_MATE_BOUND && std::abs(best) < VALUE_MATE_BOUND) {
          const U64 nonpawns = pos_.occupied() & ~(pos_.pieces(WHITE, PAWN) | pos_.pieces(BLACK, PAWN) |
                                                    pos_.pieces(WHITE, KING) | pos_.pieces(BLACK, KING));
          if (std::popcount(nonpawns) >= 5 && pos_.has_non_pawn_material(WHITE) &&
              pos_.has_non_pawn_material(BLACK)) {
            if (params.post_lmr == 1 && s >= alpha + 120 + 8 * depth && ply + depth < MAX_PLY - 2)
              ++confirm_depth;
            else if (params.post_lmr == 2 && s <= alpha + 15)
              --confirm_depth;
          }
        }
        if (trace_root) { ++re_searches; final_search_depth = confirm_depth; }
        s = -negamax(confirm_depth, -alpha - 1, -alpha, ply + 1, gives_check, excluded_line || has_excl);
        // A shallow trial is not sufficient to accept a fail-high: confirm at normal depth.
        if (confirm_depth < depth - 1 + ext && s > alpha && !stop) {
          confirm_depth = depth - 1 + ext;
          if (trace_root) { ++re_searches; final_search_depth = confirm_depth; }
          s = -negamax(confirm_depth, -alpha - 1, -alpha, ply + 1, gives_check, excluded_line || has_excl);
        }
      }
      if (s > alpha && s < beta && !stop) {
        if (trace_root) { ++re_searches; final_search_depth = confirm_depth; }
        s = -negamax(confirm_depth, -beta, -alpha, ply + 1, gives_check, excluded_line || has_excl);
      }
    }
    keys_.pop_back();
    pos_.unmake(m, u);
    ev_.pop();
    const std::uint64_t move_nodes = nodes_ - nodes_before_move;
    if (ply == 0) root_move_nodes_[detail::root_effort_index(m)] += move_nodes;
    if (trace_root && trace_records_ < 4096) {
      ++trace_records_;
      const char* bound = s >= move_beta ? "lower" : s <= move_alpha ? "upper" : "inside";
      const std::string see = m.is_capture() ? (see_ge(pos_, m, 0) ? "ge0" : "lt0") : "na";
      trace_info_("info string btroot depth " + std::to_string(depth) +
                  " alpha " + std::to_string(move_alpha) + " beta " + std::to_string(move_beta) +
                  " key " + std::to_string(pos_.key()) + " move " + m.str() +
                  " rank " + std::to_string(i + 1) + " picker " + std::to_string(picker_score) +
                  " hist " + std::to_string(hist_score) + " see " + see +
                  " tt " + std::to_string(tt_hit ? 1 : 0) +
                  " ttbound " + std::to_string(tt_hit ? int(e.bound) : -1) +
                  " ttdepth " + std::to_string(tt_hit ? int(e.depth) : -1) +
                  " ttscore " + std::to_string(tt_hit ? tt_score : 0) +
                  " ttmove " + (tt_move == Move() ? std::string("0000") : tt_move.str()) +
                  " raw_eval " + std::to_string(raw_eval) +
                  " base_eval " + std::to_string(base_eval) +
                  " eval " + std::to_string(static_eval) + " reduction " + std::to_string(r) +
                  " firstdepth " + std::to_string(first_search_depth) +
                  " finaldepth " + std::to_string(final_search_depth) +
                  " researches " + std::to_string(re_searches) +
                  " result " + std::to_string(s) + " resultbound " + bound +
                  " nodes " + std::to_string(move_nodes));
    }
    if (stop) return 0;
    if (s > best) {
      best = s;
      if (params.corr_hist) searched_best = m;
      if (s > alpha) {
        alpha = s;
        best_move = m;
        pv_[ply][ply] = m;
        for (int j = ply + 1; j < pv_len_[ply + 1]; ++j) pv_[ply][j] = pv_[ply + 1][j];
        pv_len_[ply] = pv_len_[ply + 1];
        if (s >= beta) {
          if (params.capt_hist && m.is_capture() && !m.is_promo()) {
            const int bonus = history_bonus(depth);
            auto cap_idx = [&](Move c) -> int& {
              const int vic = c.flags() == EP_CAPTURE ? PAWN : type_of(pos_.piece_on(c.to()));
              return capt_hist_[pos_.piece_on(c.from())][c.to()][vic];
            };
            update_history(cap_idx(m), bonus);
            for (int q = 0; q < n_caps; ++q) update_history(cap_idx(tried_caps[q]), -bonus);
          }
          if (quiet) {
            if (!(killers_[ply][0] == m)) { killers_[ply][1] = killers_[ply][0]; killers_[ply][0] = m; }
            if (params.hist_gravity) {
              // The cutoff move is rewarded, every quiet move searched before it is penalised.
              const int bonus = history_bonus(depth);
              update_history(history_[pos_.side][m.from()][m.to()], bonus);
              if (params.cont_hist) update_cont(ply, moved, m.to(), bonus);
              for (int q = 0; q < n_tried; ++q) {
                Move t = tried_quiets[q];
                update_history(history_[pos_.side][t.from()][t.to()], -bonus);
                if (params.cont_hist) update_cont(ply, pos_.piece_on(t.from()), t.to(), -bonus);
              }
            } else {
              int& h = history_[pos_.side][m.from()][m.to()];
              h = std::min(h + depth * depth, 1 << 20);
            }
            if (params.low_ply_hist && ply < 2 && !low_ply_history_.empty()) {
              auto update_low = [&](Move lm, int delta) {
                const std::size_t idx = (((std::size_t(ply) * 2 + std::size_t(pos_.side)) * 64 + lm.from()) * 64) + lm.to();
                std::int16_t& entry = low_ply_history_[idx];
                entry = std::int16_t(detail::bounded_history_update(entry, delta, HISTORY_MAX));
              };
              const int bonus = history_bonus(depth);
              update_low(m, bonus);
              for (int q = 0; q < n_tried; ++q) update_low(tried_quiets[q], -bonus);
            }
            if (params.pawn_hist && !pawn_history_.empty()) {
              const std::size_t pawn_base = pawn_history_base();
              auto update_pawn = [&](Move pm, int delta) {
                const int pt = type_of(pos_.piece_on(pm.from()));
                std::int16_t& entry = pawn_history_[pawn_base + std::size_t(pt) * 64 + std::size_t(pm.to())];
                entry = std::int16_t(detail::bounded_history_update(entry, delta, HISTORY_MAX));
              };
              const int bonus = history_bonus(depth);
              update_pawn(m, bonus);
              for (int q = 0; q < n_tried; ++q) update_pawn(tried_quiets[q], -bonus);
            }
          }
          break;
        }
      }
    }
    if (quiet && n_tried < 64) tried_quiets[n_tried++] = m;
    if (m.is_capture() && !m.is_promo() && n_caps < 32) tried_caps[n_caps++] = m;
  }
  Bound b = best >= beta ? BOUND_LOWER : best > orig_alpha ? BOUND_EXACT : BOUND_UPPER;
  // Learn from the search: how far did the result lie from the raw static evaluation? Only quiet best moves and informative bounds.
  if (!root_restricted && corr_ok && detail::correction_exclusion_allows_update(has_excl, excluded_line, params.corr_excl) && !in_check && !stop && std::abs(best) < VALUE_MATE_BOUND &&
      searched_best != Move() && !searched_best.is_capture() && !searched_best.is_promo() &&
      !(b == BOUND_LOWER && best <= raw_eval) && !(b == BOUND_UPPER && best >= raw_eval))
    update_correction(ply, best - raw_eval, depth);
  // A restricted root is a different move set, not a bound for the full position.
  if (!has_excl && !root_restricted) tt.store(pos_.key(), std::uint8_t(pos_.halfmove), best_move, score_to_tt(best, ply), depth, b);
  return best;
}

SearchResult Search::run(const Position& pos, const std::vector<U64>& history, const Limits& limits,
                         InfoFn info, bool clock_prepared) {
  if (!clock_prepared) prepare_clock(limits.ponder);
  start_tp_ = std::chrono::steady_clock::now();  // NPS counts from search start, ponder time included
  pos_ = pos;
  ev_.reset(pos_);
  limits_ = limits;
  keys_ = history;
  root_index_ = int(keys_.size());
  keys_.push_back(pos_.key());
  nodes_ = 0;
  staged_quiet_scores_deferred_ = staged_quiet_scores_materialized_ = 0;
  staged_picker_comparisons_avoided_ = 0;
  for (auto& k : killers_) k[0] = k[1] = Move();
  for (auto& x : excluded_) x = Move();
  if (!helper_id_) tt.new_search();

  // Time allocation: a soft limit (don't start another iteration) and a hard limit (abort).
  soft_ms_ = hard_ms_ = -1;
  int overhead = std::max(0, limits.move_overhead);
  if (limits.movetime >= 0) {
    soft_ms_ = hard_ms_ = std::max(1, limits.movetime - overhead);
  } else if (!limits.infinite && limits.time[pos.side] >= 0) {
    std::int64_t t = limits.time[pos.side], inc = limits.inc[pos.side];
    std::int64_t mtg = limits.movestogo > 0 ? std::min(limits.movestogo, 40) : params.tm_mtg;
    std::int64_t avail = std::max<std::int64_t>(1, t - overhead);
    std::int64_t base = t / mtg + inc * 3 / 4;
    hard_ms_ = std::max<std::int64_t>(1, std::min(avail, std::min(base * 3, t / 3 + inc)));
    soft_ms_ = std::max<std::int64_t>(1, std::min(base, hard_ms_));
  }

  // Check much more often on short clocks (e.g. the bot sent only 1 ms).
  // Long clocks retain the old 1024-node cadence; untimed node searches do not read the clock.
  clock_check_mask_ = hard_ms_ <= 50 ? 63 : hard_ms_ <= 250 ? 255 : 1023;

  trace_info_ = {};
  trace_records_ = 0;
  SearchResult res;
  MoveList root;
  generate_legal(pos_, root);
  if (root.n == 0) return res;  // mate or stalemate: no move
  if (params.diag_root_trace && !helper_id_) trace_info_ = info;
  res.best = root.m[0];
  auto allowed = [&](Move m) { return limits.searchmoves.empty() ||
      std::find(limits.searchmoves.begin(), limits.searchmoves.end(), m) != limits.searchmoves.end(); };
  for (Move m : root) if (allowed(m)) { res.best = m; break; }
  // When the clock expires before depth one, prefer a known legal hash move
  // to arbitrary generation order. A stale/illegal/restricted hash move cannot escape the root list.
  if (hard_ms_ >= 0) {
    TTEntry fallback;
    if (tt.probe(pos_.key(), std::uint8_t(pos_.halfmove), fallback))
      for (Move m : root) if (m == fallback.tt_move() && allowed(m)) { res.best = m; break; }
  }
  int max_depth = std::max(1, std::min(limits.depth, MAX_PLY - 1));
  if (limits.mate > 0) max_depth = std::min(max_depth, 2 * limits.mate + 1);
  root_pv_move_ = Move();
  stable_iters_ = 0;
  prev_best_ = Move();
  first_iteration_done_ = false;
  int completed_len = 0;
  Move completed_pv[MAX_PLY + 1];
  // TM07 state (read only when params.tm07 is set): previous completed iteration's score and best move, and whether the best move changed one iteration earlier.
  bool tm_have_prev = false, tm_changed_before = false;
  int tm_prev_score = 0;
  Move tm_prev_best;

  // Standard Lazy SMP iteration skipping: helper k skips iteration `depth` in blocks (size/phase tables of the usual scheme) so the threads spread over
  // neighbouring depths instead of repeating the main search.
  static constexpr int SKIP_SIZE[] = {1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3, 4, 4, 4, 4, 4, 4, 4, 4};
  static constexpr int SKIP_PHASE[] = {0, 1, 0, 1, 2, 3, 0, 1, 2, 3, 4, 5, 0, 1, 2, 3, 4, 5, 6, 7};
  for (int depth = 1; depth <= max_depth; ++depth) {
    if (helper_id_) {
      const int k = (helper_id_ - 1) % 20;
      if (depth > 1 && ((depth + SKIP_PHASE[k]) / SKIP_SIZE[k]) % 2) continue;
    }
    // Root setup and synchronous info output can consume the rest of the clock.
    // Do not begin another iteration after the hard deadline.
    if (stop || (hard_ms_ >= 0 && !pondering && elapsed_ms() >= hard_ms_)) break;
    seldepth_ = 0;
    std::fill(std::begin(root_move_nodes_), std::end(root_move_nodes_), std::uint64_t(0));
    // Aspiration windows: from depth 5 search a narrow window around the previous score and
    // widen it (doubling) on a fail-low/high; mate scores always use the full window.
    int score;
    int delta = params.asp_delta;
    bool fail_low_iter = false;  // TM07: this iteration failed low in its aspiration window
    int alpha = -VALUE_INF, beta = VALUE_INF;
    if (depth >= 5 && std::abs(res.score) < VALUE_MATE_BOUND) {
      alpha = std::max(res.score - delta, -VALUE_INF);
      beta = std::min(res.score + delta, VALUE_INF);
    }
    while (true) {
      score = negamax(depth, alpha, beta, 0);
      if (stop) break;
      if (score <= alpha) {
        fail_low_iter = true;
        beta = (alpha + beta) / 2;
        alpha = std::max(score - delta, -VALUE_INF);
      } else if (score >= beta) {
        beta = std::min(score + delta, VALUE_INF);
      } else {
        break;
      }
      delta *= 2;
      if (delta > 500) alpha = -VALUE_INF, beta = VALUE_INF;
    }
    first_iteration_done_ = first_iteration_done_ || !stop;
    if (stop) {
      // Incomplete iteration: keep the last completed result. If even depth 1 was cut short,
      // a move that already raised alpha there is still better than the unordered fallback.
      if (depth == 1 && pv_len_[0] > 0) res.best = pv_[0][0];
      break;
    }
    if (pv_len_[0] > 0) {
      completed_len = pv_len_[0];
      std::copy(pv_[0], pv_[0] + completed_len, completed_pv);
      res.best = completed_pv[0];
      res.score = score;
      res.depth = depth;
      root_pv_move_ = res.best;
    }
    std::int64_t ms = elapsed_ms();
    if (info) {
      std::string line = "info depth " + std::to_string(depth) + " seldepth " + std::to_string(seldepth_) +
                         " score " + format_score(res.score) + " nodes " + std::to_string(nodes_) +
                         " nps " + std::to_string(nps()) + " hashfull " + std::to_string(tt.hashfull()) +
                         " time " + std::to_string(ms) + " pv";
      for (int i = 0; i < completed_len; ++i) line += " " + completed_pv[i].str();
      info(line);
    }
    if (stop) break;
    if (limits.mate > 0 && res.score >= VALUE_MATE - 2 * limits.mate) break;  // mate in <= N found
    // Stop early on a single legal move or a proven mate (unless told to search on).
    bool timed = soft_ms_ >= 0;
    if (timed && !pondering && (root.n == 1 || std::abs(res.score) >= VALUE_MATE_BOUND)) break;
    // With a game clock, don't start an iteration that would likely overrun the soft limit;
    // with a fixed movetime the hard limit simply cuts the last iteration.
    double tm_scale = 1.0;
    if (params.node_tm && completed_len > 0) {
      // Node-based time management: a best move that took most of the root nodes and stays the same is "easy" (stop earlier);
      // a best move with a small node share or one that keeps changing needs more time.
      std::uint64_t total = 0;
      for (auto n : root_move_nodes_) total += n;
      const std::uint64_t best_nodes = root_move_nodes_[detail::root_effort_index(completed_pv[0])];
      const double frac = total ? double(best_nodes) / double(total) : 0.5;
      stable_iters_ = (completed_pv[0] == prev_best_) ? stable_iters_ + 1 : 0;
      prev_best_ = completed_pv[0];
      tm_scale = (1.6 - 0.8 * frac) * (1.25 - 0.05 * std::min(stable_iters_, 8));
      tm_scale = std::clamp(tm_scale, 0.5, 1.5);
    }
    if (params.tm07 && completed_len > 0) {
      // Dynamic time management: only ever extends the soft limit (factor >= 1); the hard limit, ponderhit and stop handling are untouched.
      // Mate scores (and the iteration before them) are excluded; root tablebase hits return before the search and never reach this point.
      const bool mate_free = std::abs(res.score) < VALUE_MATE_BOUND && (!tm_have_prev || std::abs(tm_prev_score) < VALUE_MATE_BOUND);
      const bool changed = tm_have_prev && completed_pv[0] != tm_prev_best;
      if (depth >= 5 && tm_have_prev && mate_free && !helper_id_) {
        double s = 1.0;
        const int drop = tm_prev_score - res.score;
        if (drop >= 100) s *= 1.5; else if (drop >= 40) s *= 1.25;
        if (changed) s *= 1.2; else if (tm_changed_before) s *= 1.1;
        if (fail_low_iter) s *= 1.15;
        tm_scale *= std::min(s, 1.8);
      }
      tm_changed_before = changed;
      tm_prev_best = completed_pv[0];
      tm_prev_score = res.score;
      tm_have_prev = true;
    }
    if (timed && !pondering && limits.movetime < 0 && double(ms) >= double(soft_ms_) * params.tm_stop_pct / 100.0 * tm_scale) break;
  }
  res.nodes = nodes_;
  res.staged_quiet_scores_avoided = staged_quiet_scores_deferred_ - staged_quiet_scores_materialized_;
  res.staged_picker_comparisons_avoided = staged_picker_comparisons_avoided_;
  res.pv.assign(completed_pv, completed_pv + completed_len);
  if (completed_len > 1) res.ponder = completed_pv[1];
  trace_info_ = {};
  return res;
}
}  // namespace bt

