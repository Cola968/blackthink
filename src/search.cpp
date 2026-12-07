#include "search.hpp"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstring>
#include "eval.hpp"
#include "see.hpp"

namespace bt {

std::string format_score(int s) {
  if (s >= VALUE_MATE_BOUND) return "mate " + std::to_string((VALUE_MATE - s + 1) / 2);
  if (s <= -VALUE_MATE_BOUND) return "mate -" + std::to_string((VALUE_MATE + s) / 2);
  return "cp " + std::to_string(s);
}

void Search::clear() {
  std::memset(history_, 0, sizeof(history_));
  std::fill(cont_.begin(), cont_.end(), std::int16_t(0));
  std::memset(corr_pawn_, 0, sizeof(corr_pawn_));
  std::memset(corr_nonpawn_, 0, sizeof(corr_nonpawn_));
  std::memset(corr_cont_, 0, sizeof(corr_cont_));
  std::memset(cap_hist_, 0, sizeof(cap_hist_));
  for (auto& row : counter_) for (auto& m : row) m = Move();
  for (auto& k : killers_) k[0] = k[1] = Move();
  tt.clear();
}

static std::int64_t now_ms() {
  return std::chrono::duration_cast<std::chrono::milliseconds>(
             std::chrono::steady_clock::now().time_since_epoch()).count();
}

void Search::ponderhit() {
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
  if (limits_.nodes && nodes_ >= limits_.nodes) stop = true;
  if ((nodes_ & 1023) == 0 && hard_ms_ >= 0 && !pondering && elapsed_ms() >= hard_ms_) stop = true;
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

// History with gravity: the update shrinks as an entry approaches the bound, so values stay
// within [-HISTORY_MAX, HISTORY_MAX] and old information decays.
static constexpr int HISTORY_MAX = 16384;
static int history_bonus(int depth) { return std::min(170 * depth - 80, 1700); }
static void update_history(int& h, int bonus) { h += bonus - h * std::abs(bonus) / HISTORY_MAX; }

static std::size_t cont_index(int table, int pp, int pt, int piece, int to) {
  return ((((std::size_t(table) * 12 + pp) * 64 + pt) * 12 + piece) * 64) + to;
}

int Search::cont_score(int ply, int piece, int to) const {
  int sum = 0;
  for (int t = 0; t < 2; ++t) {
    int back = ply - t;  // stack index of the earlier move: ply (1 ply back), ply-1 (2 plies back)
    if (back >= 1 && stack_piece_[back] != NO_PIECE)
      sum += cont_[cont_index(t, stack_piece_[back], stack_to_[back], piece, to)];
  }
  return sum;
}

void Search::update_cont(int ply, int piece, int to, int bonus) {
  for (int t = 0; t < 2; ++t) {
    int back = ply - t;
    if (back < 1 || stack_piece_[back] == NO_PIECE) continue;
    std::int16_t& h = cont_[cont_index(t, stack_piece_[back], stack_to_[back], piece, to)];
    int v = h;
    v += bonus - v * std::abs(bonus) / HISTORY_MAX;
    h = std::int16_t(v);
  }
}

// --- Correction history -------------------------------------------------------------------------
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

int Search::correction(int ply) const {
  int sum = corr_pawn_[pos_.side][pawn_index(pos_)] + corr_nonpawn_[pos_.side][WHITE][nonpawn_index(pos_, WHITE)] +
            corr_nonpawn_[pos_.side][BLACK][nonpawn_index(pos_, BLACK)];
  int n = 3;
  if (ply >= 1 && stack_piece_[ply] != NO_PIECE) { sum += corr_cont_[stack_piece_[ply]][stack_to_[ply]]; ++n; }
  return sum / (n * CORR_GRAIN);
}

void Search::update_correction(int ply, int diff, int depth) {
  const int target = std::clamp(diff, -64, 64) * CORR_GRAIN;
  const int w = std::min(depth + 1, 16);
  auto upd = [&](std::int16_t& e) {
    int v = e + (target - e) * w / 256;
    e = std::int16_t(std::clamp(v, -CORR_LIMIT, CORR_LIMIT));
  };
  upd(corr_pawn_[pos_.side][pawn_index(pos_)]);
  upd(corr_nonpawn_[pos_.side][WHITE][nonpawn_index(pos_, WHITE)]);
  upd(corr_nonpawn_[pos_.side][BLACK][nonpawn_index(pos_, BLACK)]);
  if (ply >= 1 && stack_piece_[ply] != NO_PIECE) upd(corr_cont_[stack_piece_[ply]][stack_to_[ply]]);
}

int Search::capture_victim(Move m) const {
  return m.flags() == EP_CAPTURE ? PAWN : type_of(pos_.piece_on(m.to()));
}

void Search::score_moves(const MoveList& l, int* scores, int ply, Move pv_move, bool use_cont) const {
  for (int i = 0; i < l.n; ++i) {
    Move m = l.m[i];
    int s;
    if (m == pv_move) s = 1 << 30;
    else if (m.is_capture()) {
      int victim = m.flags() == EP_CAPTURE ? PAWN : type_of(pos_.piece_on(m.to()));
      int attacker = type_of(pos_.piece_on(m.from()));
      s = PIECE_VALUE[victim] * 16 - PIECE_VALUE[attacker] / 16 + (m.is_promo() ? PIECE_VALUE[m.promo_type()] : 0);
      // Good and equal captures first (MVV-LVA); losing captures after all quiet moves.
      s += cap_hist_[pos_.piece_on(m.from())][m.to()][victim] / 2;
      s += see_ge(pos_, m, 0) ? (1 << 24) : -(1 << 24);
    } else if (m.is_promo()) s = (1 << 23) + PIECE_VALUE[m.promo_type()];
    else if (m == killers_[ply][0]) s = (1 << 22);
    else if (m == killers_[ply][1]) s = (1 << 22) - 1;
    else if (use_cont && ply >= 1 && stack_piece_[ply] != NO_PIECE && m == counter_[stack_piece_[ply]][stack_to_[ply]]) s = (1 << 22) - 2;
    else {
      s = history_[pos_.side][m.from()][m.to()];
      if (use_cont) s += cont_score(ply, pos_.piece_on(m.from()), m.to());
    }
    scores[i] = s;
  }
}

static constexpr int SE_MIN_DEPTH = 8;
static constexpr int LMR_HISTORY_DIVISOR = 8192;

// LMR reduction in plies by depth and move number: 0.75 + ln(depth) * ln(moveNumber) / 2.25
static const struct LmrTable {
  int t[64][64];
  LmrTable() {
    for (int d = 0; d < 64; ++d)
      for (int m = 0; m < 64; ++m)
        t[d][m] = (d == 0 || m == 0) ? 0 : int(0.75 + std::log(double(d)) * std::log(double(m)) / 2.25);
  }
  const int* operator[](int d) const { return t[d]; }
} LMR;

// Selection sort step: moves the best remaining move to index i.
static void pick(MoveList& l, int* scores, int i) {
  int best = i;
  for (int j = i + 1; j < l.n; ++j)
    if (scores[j] > scores[best]) best = j;
  std::swap(l.m[i], l.m[best]);
  std::swap(scores[i], scores[best]);
}

int Search::qsearch(int alpha, int beta, int ply) {
  ++nodes_;
  check_limits();
  if (stop) return 0;
  seldepth_ = std::max(seldepth_, ply);
  // Same draw rules as the main search: repetitions can arise through check evasions, and
  // the horizon node itself may be a 50-move draw (negamax hands over before checking it).
  if (is_repetition() || pos_.insufficient_material()) return 0;
  bool in_check = pos_.in_check();
  if (ply >= MAX_PLY) return in_check ? 0 : evaluate(pos_);

  MoveList all;
  generate_legal(pos_, all);
  if (all.n == 0) return in_check ? -VALUE_MATE + ply : 0;
  if (pos_.halfmove >= 100) return 0;  // 50-move rule (checked after mate, which takes precedence)

  TTEntry e;
  Move tt_move;
  if (tt.probe(pos_.key(), e)) {
    int ts = score_from_tt(e.score, ply);
    if (e.bound == BOUND_EXACT || (e.bound == BOUND_LOWER && ts >= beta) || (e.bound == BOUND_UPPER && ts <= alpha))
      return ts;
    tt_move = e.tt_move();
  }
  const int orig_alpha = alpha;
  Move best_move;

  int best = -VALUE_INF;
  if (!in_check) {
    best = evaluate(pos_);  // stand pat
    if (best >= beta) return best;
    alpha = std::max(alpha, best);
  }
  // In check every evasion is searched; otherwise only captures and promotions.
  MoveList l;
  for (Move m : all) {
    if (in_check || m.is_promo()) { l.add(m); continue; }
    // Captures that lose material by static exchange are not worth searching at the horizon.
    if (m.is_capture() && see_ge(pos_, m, 0)) l.add(m);
  }
  int scores[256];
  score_moves(l, scores, ply, tt_move);
  for (int i = 0; i < l.n; ++i) {
    pick(l, scores, i);
    Undo u;
    pos_.make(l.m[i], u);
    keys_.push_back(pos_.key());
    int s = -qsearch(-beta, -alpha, ply + 1);
    keys_.pop_back();
    pos_.unmake(l.m[i], u);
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
  tt.store(pos_.key(), best_move, score_to_tt(best, ply), 0, b);
  return best;
}

int Search::negamax(int depth, int alpha, int beta, int ply) {
  pv_len_[ply] = ply;
  if (ply > 0) {
    if (is_repetition() || pos_.insufficient_material()) return 0;
    // Mate distance pruning keeps mate scores honest and cheap.
    alpha = std::max(alpha, -VALUE_MATE + ply);
    beta = std::min(beta, VALUE_MATE - ply - 1);
    if (alpha >= beta) return alpha;
  }
  bool in_check = pos_.in_check();
  const bool excluding = !(excluded_[ply] == Move());
  if (in_check && ply < MAX_PLY / 2 && !excluding) ++depth;  // check extension (bounded)
  if (depth <= 0) return qsearch(alpha, beta, ply);
  ++nodes_;
  check_limits();
  if (stop) return 0;
  seldepth_ = std::max(seldepth_, ply);
  if (ply >= MAX_PLY) return evaluate(pos_);

  MoveList l;
  generate_legal(pos_, l);
  if (l.n == 0) return in_check ? -VALUE_MATE + ply : 0;  // checkmate or stalemate
  if (ply == 0 && !limits_.searchmoves.empty()) {
    MoveList f;
    for (Move m : l)
      if (std::find(limits_.searchmoves.begin(), limits_.searchmoves.end(), m) != limits_.searchmoves.end()) f.add(m);
    if (f.n) l = f;
  }
  if (pos_.halfmove >= 100) return 0;                     // 50-move rule (mate takes precedence)

  // PV nodes (open window) take no hash cutoffs, so the principal variation stays intact.
  const bool pv_node = beta - alpha > 1;
  TTEntry e;
  Move tt_move;
  bool tt_found = false;
  int tt_score = 0, tt_depth = 0;
  Bound tt_bound = BOUND_UPPER;
  if (tt.probe(pos_.key(), e)) {
    tt_move = e.tt_move();
    int ts = score_from_tt(e.score, ply);
    tt_found = true;
    tt_score = ts;
    tt_depth = e.depth;
    tt_bound = Bound(e.bound);
    if (!pv_node && !excluding && e.depth >= depth &&
        (e.bound == BOUND_EXACT || (e.bound == BOUND_LOWER && ts >= beta) || (e.bound == BOUND_UPPER && ts <= alpha)))
      return ts;
  }
  const int orig_alpha = alpha;
  Move best_move;

  // Static evaluation, computed once per node (not meaningful in check).
  // Pawn endings are exact-calculation territory (zugzwang, opposition): no learned correction there.
  const bool corr_ok = pos_.has_non_pawn_material(WHITE) && pos_.has_non_pawn_material(BLACK);
  const int raw_eval = in_check ? -VALUE_INF : evaluate(pos_);
  const int static_eval = in_check ? -VALUE_INF : raw_eval + (corr_ok ? correction(ply) : 0);

  // Reverse futility pruning: at shallow depth in a non-PV node, a position whose static
  // evaluation exceeds beta by a depth-scaled margin is assumed to hold beta without searching.
  // Never in check, never near mate scores (a pruned node must not hide a forced mate).
  constexpr int RFP_MAX_DEPTH = 6, RFP_MARGIN = 80;
  if (!pv_node && !in_check && ply > 0 && depth <= RFP_MAX_DEPTH && std::abs(beta) < VALUE_MATE_BOUND &&
      static_eval - RFP_MARGIN * depth >= beta)
    return static_eval - RFP_MARGIN * depth;

  // Null-move pruning: if passing still leaves us >= beta, a real move almost surely does
  // too. Zugzwang protection: never with only king and pawns or with very few legal moves
  // (blocked positions where every move hurts), never twice in a row, and from depth 10 a
  // cutoff must be confirmed by a reduced search without null moves.
  constexpr int NMP_MIN_MOVES = 4;
  if (!pv_node && !in_check && ply > 0 && depth >= 3 && !excluding && !after_null_[ply] && ply >= nmp_min_ply_ &&
      std::abs(beta) < VALUE_MATE_BOUND && l.n >= NMP_MIN_MOVES && pos_.has_non_pawn_material(pos_.side) &&
      static_eval >= beta) {
    int R = 3 + depth / 6;
    Undo u;
    pos_.make_null(u);
    keys_.push_back(pos_.key());
    stack_piece_[ply + 1] = NO_PIECE;
    after_null_[ply + 1] = true;
    int s = -negamax(depth - 1 - R, -beta, -beta + 1, ply + 1);
    after_null_[ply + 1] = false;
    keys_.pop_back();
    pos_.unmake_null(u);
    if (stop) return 0;
    if (s >= beta) {
      if (s >= VALUE_MATE_BOUND) s = beta;  // a mate found after passing is not proven
      if (depth < 10) return s;
      int saved = nmp_min_ply_;
      nmp_min_ply_ = ply + 3 * (depth - R) / 4;
      int v = negamax(depth - R, beta - 1, beta, ply);
      nmp_min_ply_ = saved;
      if (stop) return 0;
      if (v >= beta) return s;
    }
  }

  // Ordering: hash move, else (at the root) the previous iteration's best move.
  Move first = !(tt_move == Move()) ? tt_move : ply == 0 ? root_pv_move_ : Move();
  int scores[256];
  score_moves(l, scores, ply, first, true);

  int best = -VALUE_INF;
  Move tried_quiets[64];  // quiet moves searched at this node, for the history malus on a cutoff
  int n_tried = 0;
  Move tried_caps[32];  // captures searched at this node (capture-history malus on a cutoff)
  int n_caps = 0;
  for (int i = 0; i < l.n; ++i) {
    pick(l, scores, i);
    Move m = l.m[i];
    if (m == excluded_[ply]) continue;
    bool quiet = !m.is_capture() && !m.is_promo();
    bool killer = m == killers_[ply][0] || m == killers_[ply][1];
    const int moved = pos_.piece_on(m.from());
    const int hist_score = quiet ? history_[pos_.side][m.from()][m.to()] + cont_score(ply, moved, m.to()) : 0;
    stack_piece_[ply + 1] = moved;
    stack_to_[ply + 1] = m.to();
    // Singular extension: if every alternative to the hash move fails well below the hash score at
    // reduced depth, the hash move is forced and is searched one ply deeper. If even the
    // alternatives reach beta (multi-cut), the node is assumed to fail high.
    int ext = 0;
    if (depth >= SE_MIN_DEPTH && ply > 0 && ply < MAX_PLY / 2 && !excluding && m == tt_move && tt_found &&
        tt_depth >= depth - 3 && (tt_bound == BOUND_LOWER || tt_bound == BOUND_EXACT) &&
        std::abs(tt_score) < VALUE_MATE_BOUND) {
      const int sing_beta = tt_score - 2 * depth;
      excluded_[ply] = m;
      int v = negamax((depth - 1) / 2, sing_beta - 1, sing_beta, ply);
      excluded_[ply] = Move();
      if (stop) return 0;
      if (v < sing_beta) ext = 1;
      else if (sing_beta >= beta) return sing_beta;
    }
    Undo u;
    pos_.make(m, u);
    keys_.push_back(pos_.key());
    bool gives_check = pos_.in_check();
    // Late move reductions: late quiet moves (well ordered after hash move, captures and
    // killers) are first searched at reduced depth; tactical moves are never reduced.
    int r = 0;
    if (depth >= 3 && i >= (pv_node ? 3 : 2) && quiet && !killer && !in_check && !gives_check) {
      r = LMR[std::min(depth, 63)][std::min(i, 63)] - (pv_node ? 1 : 0);
      // History-dependent: moves that have recently caused cutoffs are reduced less, moves that
      // have repeatedly failed are reduced more (at most two plies either way).
      r -= std::clamp(hist_score / LMR_HISTORY_DIVISOR, -2, 2);
      r = std::clamp(r, 0, depth - 2);
    }
    // Principal variation search: the first move gets the full window; later moves are
    // only proven worse with a null window and re-searched if they unexpectedly beat alpha.
    int s;
    if (i == 0) {
      s = -negamax(depth - 1 + ext, -beta, -alpha, ply + 1);
    } else {
      s = -negamax(depth - 1 - r, -alpha - 1, -alpha, ply + 1);
      if (s > alpha && r > 0 && !stop) s = -negamax(depth - 1, -alpha - 1, -alpha, ply + 1);
      if (s > alpha && s < beta && !stop) s = -negamax(depth - 1, -beta, -alpha, ply + 1);
    }
    keys_.pop_back();
    pos_.unmake(m, u);
    if (stop) return 0;
    if (s > best) {
      best = s;
      if (s > alpha) {
        alpha = s;
        best_move = m;
        pv_[ply][ply] = m;
        for (int j = ply + 1; j < pv_len_[ply + 1]; ++j) pv_[ply][j] = pv_[ply + 1][j];
        pv_len_[ply] = pv_len_[ply + 1];
        if (s >= beta) {
          if (quiet) {
            if (!(killers_[ply][0] == m)) { killers_[ply][1] = killers_[ply][0]; killers_[ply][0] = m; }
            // The cutoff move is rewarded, every quiet move searched before it is penalised.
            int bonus = history_bonus(depth);
            update_history(history_[pos_.side][m.from()][m.to()], bonus);
            update_cont(ply, moved, m.to(), bonus);
            if (ply >= 1 && stack_piece_[ply] != NO_PIECE) counter_[stack_piece_[ply]][stack_to_[ply]] = m;
            for (int q = 0; q < n_tried; ++q) {
              Move t = tried_quiets[q];
              update_history(history_[pos_.side][t.from()][t.to()], -bonus);
              update_cont(ply, pos_.piece_on(t.from()), t.to(), -bonus);
            }
          }
          if (m.is_capture()) {
            int bonus = history_bonus(depth);
            auto upd = [&](Move c, int b) {
              std::int16_t& h = cap_hist_[pos_.piece_on(c.from())][c.to()][capture_victim(c)];
              int v = h;
              v += b - v * std::abs(b) / HISTORY_MAX;
              h = std::int16_t(v);
            };
            upd(m, bonus);
            for (int q = 0; q < n_caps; ++q) upd(tried_caps[q], -bonus);
          }
          break;
        }
      }
    }
    if (quiet && n_tried < 64) tried_quiets[n_tried++] = m;
    else if (m.is_capture() && n_caps < 32) tried_caps[n_caps++] = m;
  }
  Bound b = best >= beta ? BOUND_LOWER : best > orig_alpha ? BOUND_EXACT : BOUND_UPPER;
  if (!excluding) {
    // Learn from the search: how far did the result lie from the raw static evaluation? Only
    // quiet best moves and bounds that are informative about the evaluation are used.
    if (corr_ok && !in_check && !stop && std::abs(best) < VALUE_MATE_BOUND && !(best_move.is_capture() || best_move.is_promo()) &&
        !(b == BOUND_LOWER && best <= raw_eval) && !(b == BOUND_UPPER && best >= raw_eval))
      update_correction(ply, best - raw_eval, depth);
    tt.store(pos_.key(), best_move, score_to_tt(best, ply), depth, b);
  }
  return best;
}

SearchResult Search::run(const Position& pos, const std::vector<U64>& history, const Limits& limits,
                         InfoFn info) {
  start_ms_ = now_ms();
  start_tp_ = std::chrono::steady_clock::now();  // NPS counts from search start, ponder time included
  pos_ = pos;
  limits_ = limits;
  keys_ = history;
  root_index_ = int(keys_.size());
  keys_.push_back(pos_.key());
  nodes_ = 0;
  pondering = limits.ponder;
  for (auto& k : killers_) k[0] = k[1] = Move();
  for (auto& x : excluded_) x = Move();
  tt.new_search();

  // Time allocation: a soft limit (don't start another iteration) and a hard limit (abort).
  soft_ms_ = hard_ms_ = -1;
  int overhead = std::max(0, limits.move_overhead);
  if (limits.movetime >= 0) {
    soft_ms_ = hard_ms_ = std::max(1, limits.movetime - overhead);
  } else if (!limits.infinite && limits.time[pos.side] >= 0) {
    std::int64_t t = limits.time[pos.side], inc = limits.inc[pos.side];
    std::int64_t mtg = limits.movestogo > 0 ? std::min(limits.movestogo, 40) : 30;
    std::int64_t avail = std::max<std::int64_t>(1, t - overhead);
    std::int64_t base = t / mtg + inc * 3 / 4;
    hard_ms_ = std::max<std::int64_t>(1, std::min(avail, std::min(base * 3, t / 3 + inc)));
    soft_ms_ = std::max<std::int64_t>(1, std::min(base, hard_ms_));
  }

  SearchResult res;
  MoveList root;
  generate_legal(pos_, root);
  if (root.n == 0) return res;  // mate or stalemate: no move
  res.best = root.m[0];
  for (Move m : root)  // a searchmoves restriction also applies to the fallback move
    if (std::find(limits.searchmoves.begin(), limits.searchmoves.end(), m) != limits.searchmoves.end()) { res.best = m; break; }
  int max_depth = std::max(1, std::min(limits.depth, MAX_PLY - 1));
  if (limits.mate > 0) max_depth = std::min(max_depth, 2 * limits.mate + 1);
  root_pv_move_ = Move();
  int completed_len = 0;
  Move completed_pv[MAX_PLY + 1];

  for (int depth = 1; depth <= max_depth; ++depth) {
    seldepth_ = 0;
    // Aspiration windows: from depth 5 search a narrow window around the previous score and
    // widen it (doubling) on a fail-low/high; mate scores always use the full window.
    int score;
    int delta = 25;
    int alpha = -VALUE_INF, beta = VALUE_INF;
    if (depth >= 5 && std::abs(res.score) < VALUE_MATE_BOUND) {
      alpha = std::max(res.score - delta, -VALUE_INF);
      beta = std::min(res.score + delta, VALUE_INF);
    }
    while (true) {
      score = negamax(depth, alpha, beta, 0);
      if (stop) break;
      if (score <= alpha) {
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
    if (timed && !pondering && limits.movetime < 0 && ms >= soft_ms_ / 2) break;
  }
  res.nodes = nodes_;
  res.pv.assign(completed_pv, completed_pv + completed_len);
  if (completed_len > 1) res.ponder = completed_pv[1];
  return res;
}
}  // namespace bt
