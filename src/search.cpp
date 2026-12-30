#include "search.hpp"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include "attacks.hpp"
#include "eval.hpp"
#include "see.hpp"

namespace bt {
namespace {
constexpr int HIST_MAX = 16384;
constexpr int CORR_LIMIT = 1024;
inline void gravity(std::int16_t& h, int bonus) {
  bonus = std::clamp(bonus, -HIST_MAX, HIST_MAX);
  h = std::int16_t(h + bonus - h * std::abs(bonus) / HIST_MAX);
}
std::int64_t now_ms() {
  return std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();
}
inline bool is_mate(int s) { return std::abs(s) >= VALUE_MATE_BOUND; }

// Squares attacked by `by`; the two partial sets are attacks by cheaper pieces (pawns; pawns and minors; those and rooks).
struct Threats { U64 all, pawn, minor, rook; };
Threats threats_by(const Position& p, Color by) {
  Threats t;
  const U64 occ = p.occupied();
  t.pawn = att::pawn_all(by, p.pieces(by, PAWN));
  t.minor = t.pawn;
  for (U64 b = p.pieces(by, KNIGHT); b; b &= b - 1) t.minor |= att::T.knight[__builtin_ctzll(b)];
  for (U64 b = p.pieces(by, BISHOP); b; b &= b - 1) t.minor |= att::bishop(__builtin_ctzll(b), occ);
  t.rook = t.minor;
  for (U64 b = p.pieces(by, ROOK); b; b &= b - 1) t.rook |= att::rook(__builtin_ctzll(b), occ);
  t.all = t.rook | att::T.king[p.king_sq(by)];
  for (U64 b = p.pieces(by, QUEEN); b; b &= b - 1) { const int s = __builtin_ctzll(b); t.all |= att::rook(s, occ) | att::bishop(s, occ); }
  return t;
}
}  // namespace

std::string format_score(int s) {
  if (s >= VALUE_MATE_BOUND) return "mate " + std::to_string((VALUE_MATE - s + 1) / 2);
  if (s <= -VALUE_MATE_BOUND) return "mate -" + std::to_string((VALUE_MATE + s) / 2);
  return "cp " + std::to_string(s);
}

Search::Search(std::size_t hash_mb) : tt(hash_mb), pawn_hist_(std::size_t(PAWN_HIST_SIZE) * 12 * 64), cont_(std::size_t(13) * 64 * 12 * 64) { apply_params(); }

void Search::apply_params() {
  for (int i = 1; i < 256; ++i) {  // reduction = base + table[depth] * table[move number], in 1/1024 ply
    red_quiet_[i] = int(std::sqrt(params.LmrMul * 1.0) * std::log(double(i)) * 32);
    red_capt_[i] = int(std::sqrt(params.LmrCaptMul * 1.0) * std::log(double(i)) * 32);
  }
}

void Search::clear() {
  std::memset(history_, 0, sizeof history_);
  std::memset(capt_hist_, 0, sizeof capt_hist_);
  std::memset(lmr_learn_, 0, sizeof lmr_learn_);
  std::fill(pawn_hist_.begin(), pawn_hist_.end(), std::int16_t(0));
  std::fill(cont_.begin(), cont_.end(), std::int16_t(0));
  std::memset(corr_pawn_, 0, sizeof corr_pawn_);
  std::memset(corr_minor_, 0, sizeof corr_minor_);
  std::memset(corr_nonpawn_, 0, sizeof corr_nonpawn_);
  std::memset(corr_cont_, 0, sizeof corr_cont_);
  last_score_ = -VALUE_INF;
  if (!helper_id_) tt.clear();
}

void Search::prepare_clock(bool ponder) { start_ms_ = now_ms(); pondering = ponder; }
void Search::ponderhit() {
  if (!pondering) return;
  start_ms_ = now_ms();  // our clock starts when the opponent plays the predicted move
  pondering = false;
}
std::int64_t Search::elapsed_ms() const { return now_ms() - start_ms_; }
std::uint64_t Search::nps() const {
  const auto us = std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now() - start_tp_).count();
  return us > 0 ? nodes_ * 1000000ULL / std::uint64_t(us) : 0;
}

void Search::check_limits() {
  if (limits_.nodes && nodes_ >= limits_.nodes && first_iteration_done_) stop = true;  // the depth-1 iteration is never cut by a node limit
  if (hard_ms_ >= 0 && (nodes_ == 1 || (nodes_ & clock_check_mask_) == 0) && !pondering && elapsed_ms() >= hard_ms_) stop = true;
}

// A repetition inside the search path counts at once; one that only occurred in the game needs a genuine threefold repetition.
bool Search::is_repetition(int ply) const {
  const int n = int(keys_.size()), limit = std::min(pos_.halfmove, n - 1);
  const U64 k = keys_.back();
  int earlier = 0;
  for (int i = 4; i <= limit; i += 2)
    if (keys_[std::size_t(n - 1 - i)] == k && (i <= ply || ++earlier >= 2)) return true;
  return false;
}

// Every reversible move (piece, from, to) under the key change it causes; both directions of a move have the same key change.
namespace {
struct ReversibleMoves {
  struct Entry { U64 key = 0; std::uint8_t piece = 0, a = 0, b = 0; };
  std::vector<Entry> t = std::vector<Entry>(16384);
  ReversibleMoves() {
    for (int p = 0; p < 12; ++p) {
      if (p % 6 == PAWN) continue;
      for (int a = 0; a < 64; ++a)
        for (int b = a + 1; b < 64; ++b)
          if (reach(p, a, 0) & att::bit(b)) {
            const U64 k = zobrist_piece(p, a) ^ zobrist_piece(p, b) ^ zobrist_side();
            std::size_t i = k & 16383;
            while (t[i].key) i = (i + 1) & 16383;
            t[i] = {k, std::uint8_t(p), std::uint8_t(a), std::uint8_t(b)};
          }
    }
  }
  static U64 reach(int p, int s, U64 occ) {
    switch (p % 6) {
      case KNIGHT: return att::T.knight[s];
      case BISHOP: return att::bishop(s, occ);
      case ROOK: return att::rook(s, occ);
      case QUEEN: return att::bishop(s, occ) | att::rook(s, occ);
      default: return att::T.king[s];
    }
  }
  const Entry* find(U64 k) const {
    for (std::size_t i = k & 16383; t[i].key; i = (i + 1) & 16383) if (t[i].key == k) return &t[i];
    return nullptr;
  }
};
}  // namespace
bool Search::can_repeat(int ply) const {
  static const ReversibleMoves moves;
  const int n = int(keys_.size()), limit = std::min({pos_.halfmove, n - 1, ply});
  for (int i = 3; i <= limit; i += 2)
    if (const auto* e = moves.find(keys_.back() ^ keys_[std::size_t(n - 1 - i)])) {
      const int at = pos_.piece_on(e->a) == e->piece ? e->a : e->b, other = at == e->a ? e->b : e->a;
      if (pos_.piece_on(at) == e->piece && color_of(e->piece) == pos_.side && pos_.piece_on(other) == NO_PIECE && (ReversibleMoves::reach(e->piece, at, pos_.occupied()) & att::bit(other))) return true;
    }
  return false;
}

// ------------------------------------------------------------------ histories
void Search::update_cont(Stack* ss, int piece, int to, int bonus) {
  static constexpr int W[7] = {0, 1024, 900, 500, 700, 0, 450};
  for (int i : {1, 2, 3, 4, 6}) {
    if ((ss->in_check && i > 2) || (ss - i)->piece == NO_PIECE) continue;
    gravity((ss - i)->cont[piece][to], bonus * W[i] / 1024);
  }
}

void Search::update_quiet(Stack* ss, Move m, int bonus) {
  const int pc = pos_.piece_on(m.from());
  gravity(main_history(ss, m), bonus);
  if (ss - stack_ < 4) gravity(low_ply_[ss - stack_][m.v & 4095], bonus);
  gravity(pawn_history(pc)[m.to()], bonus);
  update_cont(ss, pc, m.to(), bonus);
}

int Search::quiet_history(const Stack* ss, Move m) const {
  auto* self = const_cast<Search*>(this);
  const int pc = pos_.piece_on(m.from()), to = m.to();
  return 2 * self->main_history(ss, m) + self->pawn_history(pc)[to] + (ss - 1)->cont[pc][to] + (ss - 2)->cont[pc][to];
}

// Networks trained on labels up to 1000 saturate there. EvalMat adds the material lead (percent) once the evaluation is above 600, EvalMop drives a
// bare king to the edge and brings the own king closer. Both are off by default.
#ifdef UNC_STAT
static double unc_stat[3];
static struct UncOut { ~UncOut() { std::fprintf(stderr, "nodes depth>=2 %.0f mean unc %.2f with own value %.3f\n", unc_stat[0], unc_stat[1] / unc_stat[0], unc_stat[2] / unc_stat[0]); } } unc_out;
#endif
int Search::static_eval(int* unc) {
  const int v = ev_.evaluate(pos_, unc);
  if (!(params.EvalMat | params.EvalMop) || std::abs(v) <= 600) return v;
  const Color win = v > 0 ? pos_.side : ~pos_.side;
  int lead = 0;
  for (int t = PAWN; t < KING; ++t)
    lead += PIECE_VALUE[t] * (__builtin_popcountll(pos_.pieces(win, PieceType(t))) - __builtin_popcountll(pos_.pieces(~win, PieceType(t))));
  int add = std::max(lead, 0) * params.EvalMat / 100;
  if (params.EvalMop && __builtin_popcountll(pos_.occupied(~win)) == 1) {
    const int k = pos_.king_sq(~win), o = pos_.king_sq(win), f = k & 7, r = k >> 3;
    add += params.EvalMop * (2 * (std::max(3 - f, f - 4) + std::max(3 - r, r - 4)) + 14 - std::abs(f - (o & 7)) - std::abs(r - (o >> 3)));
  }
  add = add * std::min(std::abs(v) - 600, 300) / 300;
  return v > 0 ? v + add : v - add;
}

int Search::evaluate_corrected(int raw, int ply) {
  const Color us = pos_.side;
  Stack* ss = stack_ + ply;
  int c = params.CorrPawn * corr_pawn_[us][pos_.pawn_key() & (CORR_SIZE - 1)] + params.CorrMinor * corr_minor_[us][pos_.minor_key() & (CORR_SIZE - 1)] +
          params.CorrNonPawn * (corr_nonpawn_[us][WHITE][pos_.nonpawn_key(WHITE) & (CORR_SIZE - 1)] + corr_nonpawn_[us][BLACK][pos_.nonpawn_key(BLACK) & (CORR_SIZE - 1)]);
  const Move last = (ss - 1)->move;
  if (!(last == Move()))
    for (int i : {2, 4})
      if ((ss - i)->piece != NO_PIECE) c += params.CorrCont * corr_cont_[i == 4][(ss - i)->piece * 64 + (ss - i)->move.to()][(ss - 1)->piece * 64 + last.to()];
  ss->corr = c / 1024;
  raw = raw * (220 - pos_.halfmove) / 220;
  return std::clamp(raw + c / 1024, -VALUE_MATE_BOUND + 1, VALUE_MATE_BOUND - 1);
}

void Search::update_correction(int ply, int diff, int depth) {
  const int bonus = std::clamp(diff * depth / 8, -CORR_LIMIT / 4, CORR_LIMIT / 4);
  auto upd = [&](std::int16_t& e, int b) { e = std::int16_t(e + b - e * std::abs(b) / CORR_LIMIT); };
  const Color us = pos_.side;
  Stack* ss = stack_ + ply;
  upd(corr_pawn_[us][pos_.pawn_key() & (CORR_SIZE - 1)], bonus);
  upd(corr_minor_[us][pos_.minor_key() & (CORR_SIZE - 1)], bonus);
  for (Color c : {WHITE, BLACK}) upd(corr_nonpawn_[us][c][pos_.nonpawn_key(c) & (CORR_SIZE - 1)], bonus);
  const Move last = (ss - 1)->move;
  if (!(last == Move()))
    for (int i : {2, 4})
      if ((ss - i)->piece != NO_PIECE) upd(corr_cont_[i == 4][(ss - i)->piece * 64 + (ss - i)->move.to()][(ss - 1)->piece * 64 + last.to()], bonus);
}

// ------------------------------------------------------------------ staged move ordering
class MovePicker {
 public:
  // see_threshold: captures below it are deferred (main search) or dropped (tactical only).
  MovePicker(Search& s, Search::Stack* ss, Move tt, bool tactical_only, int see_threshold, const Threats* th = nullptr)
      : s_(s), ss_(ss), tt_(tt), th_(th), tactical_(tactical_only), see_(see_threshold) {
    if (ss->in_check) {
      generate_legal(s.pos_, list_);
      bool found = false;
      for (Move m : list_) found |= m == tt;
      if (!found) tt_ = Move();
      stage_ = EVASIONS;
      for (int i = 0; i < list_.n; ++i) {
        const Move m = list_.m[i];
        score_[i] = m == tt_ ? 1 << 30 : (m.is_capture() || m.is_promo()) ? (1 << 28) + capture_score(m) : s.quiet_history(ss, m);
      }
    } else {
      if (!(tt == Move()) && ((tactical_only && !m_tactical(tt)) || !is_legal(s.pos_, tt))) tt_ = Move();
      stage_ = tt_ == Move() ? GEN_CAPT : TT;
    }
  }
  bool skip_quiets = false;
  int legal_evasions() const { return list_.n; }

  Move next() {
    switch (stage_) {
      case TT: stage_ = GEN_CAPT; return tt_;
      case GEN_CAPT:
        pinned_ = s_.pos_.absolute_pins(s_.pos_.side);
        generate_tactical_nocheck(s_.pos_, list_, pinned_);
        for (int i = 0; i < list_.n; ++i) score_[i] = capture_score(list_.m[i]);
        stage_ = CAPT;
        [[fallthrough]];
      case CAPT:
        while (cur_ < list_.n) {
          const Move m = pick();
          if (m == tt_) continue;
          if ((m.is_promo() && m.promo_type() != QUEEN) || !see_ge(s_.pos_, m, see_)) { bad_[n_bad_++] = m; continue; }
          return m;
        }
        if (tactical_) return Move();
        stage_ = GEN_QUIET;
        [[fallthrough]];
      case GEN_QUIET:
        if (!skip_quiets) {
          list_.n = cur_ = 0;
          generate_quiet_nocheck(s_.pos_, list_, pinned_);
          score_quiets();
        }
        stage_ = QUIETS;
        [[fallthrough]];
      case QUIETS:
        while (!skip_quiets && cur_ < list_.n) {
          const Move m = pick();
          if (!(m == tt_)) return m;
        }
        stage_ = BAD;
        [[fallthrough]];
      case BAD: return bad_i_ < n_bad_ ? bad_[bad_i_++] : Move();
      case EVASIONS:
        while (cur_ < list_.n) {
          const Move m = pick();
          if (skip_quiets && !m_tactical(m)) continue;
          return m;
        }
    }
    return Move();
  }

 private:
  enum Stage { TT, GEN_CAPT, CAPT, GEN_QUIET, QUIETS, BAD, EVASIONS };
  static bool m_tactical(Move m) { return m.is_capture() || m.is_promo(); }
  Move pick() {
    int best = cur_;
    for (int j = cur_ + 1; j < list_.n; ++j)
      if (score_[j] > score_[best]) best = j;
    std::swap(list_.m[cur_], list_.m[best]);
    std::swap(score_[cur_], score_[best]);
    return list_.m[cur_++];
  }
  int capture_score(Move m) const {
    const int victim = !m.is_capture() ? 0 : m.flags() == EP_CAPTURE ? PIECE_VALUE[PAWN] : PIECE_VALUE[type_of(s_.pos_.piece_on(m.to()))];
    return (victim + (m.is_promo() ? PIECE_VALUE[m.promo_type()] : 0)) * 32 + s_.capture_history(m);
  }
  void score_quiets() {
    const Position& p = s_.pos_;
    const auto ci = p.check_info();
    const std::int16_t* pawn_hist = s_.pawn_history(0);
    for (int i = 0; i < list_.n; ++i) {
      const Move m = list_.m[i];
      const int from = m.from(), to = m.to(), pc = p.piece_on(from);
      int v = 2 * s_.main_history(ss_, m) + 2 * pawn_hist[pc * 64 + to];
      v += (ss_ - 1)->cont[pc][to] + (ss_ - 2)->cont[pc][to] + (ss_ - 3)->cont[pc][to] / 2 + (ss_ - 4)->cont[pc][to] + (ss_ - 6)->cont[pc][to] / 2;
      if (m == ss_->killer) v += 16000;
      if (s_.params.LowPly && ss_ - s_.stack_ < 4) v += s_.low_ply_[ss_ - s_.stack_][m.v & 4095] * s_.params.LowPly / 4;
      if ((ci.squares[type_of(pc)] & att::bit(to)) && see_ge(p, m, -50)) v += 12000;
      if (th_) {
        const PieceType t = type_of(pc);
        const U64 danger = t == QUEEN ? th_->rook : t == ROOK ? th_->minor : (t == KNIGHT || t == BISHOP) ? th_->pawn : 0;
        const int w = t == QUEEN ? 18000 : t == ROOK ? 13000 : 9000;
        if (danger & att::bit(from)) v += w;
        if (danger & att::bit(to)) v -= w;
      }
      score_[i] = v;
    }
  }
  Search& s_;
  Search::Stack* ss_;
  Move tt_;
  const Threats* th_;
  bool tactical_;
  U64 pinned_ = 0;
  int see_, stage_ = TT, cur_ = 0, n_bad_ = 0, bad_i_ = 0;
  MoveList list_;
  int score_[256];
  Move bad_[256];
};

void Search::make(Stack* ss, Move m, Undo& u) {
  const int pc = pos_.piece_on(m.from());
  ss->move = m;
  ss->piece = pc;
  ss->cont = reinterpret_cast<std::int16_t(*)[64]>(cont_.data() + (std::size_t(pc) * 64 + std::size_t(m.to())) * 768);
  ev_.push(pos_, m);
  pos_.make(m, u);
  tt.prefetch(pos_.key());
  keys_.push_back(pos_.key());
}
void Search::unmake(Move m, const Undo& u) {
  keys_.pop_back();
  pos_.unmake(m, u);
  ev_.pop();
}

// ------------------------------------------------------------------ quiescence search
template <bool PV>
int Search::qsearch(int alpha, int beta, int ply, int qply) {
  ++nodes_;
  check_limits();
  if (stop) return 0;
  Stack* ss = stack_ + ply;
  if (PV) { pv_len_[ply] = ply; seldepth_ = std::max(seldepth_, ply); }
  if (is_repetition(ply) || pos_.insufficient_material()) return draw_score();
  const bool in_check = ss->in_check = pos_.in_check();
  if (pos_.halfmove >= 100) return in_check && !has_legal_move(pos_, 1) ? -VALUE_MATE + ply : 0;  // mate takes precedence over the 50-move draw
  if (ply >= MAX_PLY) return in_check ? (has_legal_move(pos_, 1) ? 0 : -VALUE_MATE + ply) : static_eval();

  TTEntry e;
  const bool hit = tt.probe(pos_.key(), std::uint8_t(pos_.halfmove), e);
  const int tt_score = hit ? score_from_tt(e.score, ply) : 0;
  if (!PV && hit && tt_mate_usable(e.score, pos_.halfmove) &&
      (e.bound == BOUND_EXACT || (e.bound == BOUND_LOWER && tt_score >= beta) || (e.bound == BOUND_UPPER && tt_score <= alpha))) return tt_score;
  const bool tt_pv = PV || (hit && e.pv);

  int best = -VALUE_INF, raw = EVAL_NONE, fut = -VALUE_INF;
  if (!in_check) {
    raw = hit && e.eval != EVAL_NONE ? e.eval : static_eval();
    best = ss->eval = evaluate_corrected(raw, ply);
    if (hit && e.bound != BOUND_NONE && !is_mate(tt_score) && (e.bound == BOUND_EXACT || (e.bound == BOUND_LOWER) == (tt_score > best))) best = tt_score;
    if (best >= beta) {
      if (!has_legal_move(pos_, 0)) return 0;
      if (!is_mate(best)) best = (best + beta) / 2;
      if (!hit) tt.store(pos_.key(), std::uint8_t(pos_.halfmove), Move(), score_to_tt(best, ply), raw, 0, BOUND_LOWER, tt_pv);
      return best;
    }
    alpha = std::max(alpha, best);
    fut = ss->eval + params.QsFut;
  } else {
    ss->eval = -VALUE_INF;
    ss->threats = params.QsThr ? threats_by(pos_, ~pos_.side).all : 0;
  }

  Move best_move;
  MovePicker mp(*this, ss, hit ? e.tt_move() : Move(), !in_check, -params.QsSee);
  if (in_check && mp.legal_evasions() == 0) return -VALUE_MATE + ply;
  int moves = 0;
  for (Move m; !((m = mp.next()) == Move());) {
    ++moves;
    if (best > -VALUE_MATE_BOUND && !in_check) {
      if (!m.is_promo() && !pos_.gives_check(m)) {
        if (moves > params.QsMoves) continue;
        const int gain = m.flags() == EP_CAPTURE ? PIECE_VALUE[PAWN] : PIECE_VALUE[type_of(pos_.piece_on(m.to()))];
        if (fut + gain <= alpha) { best = std::max(best, fut + gain); continue; }
        if (fut <= alpha && !see_ge(pos_, m, 1)) { best = std::max(best, fut); continue; }
      }
    } else if (best > -VALUE_MATE_BOUND && moves > 1) mp.skip_quiets = true;  // one evasion held: only captures can still improve
    Undo u;
    make(ss, m, u);
    const int s = -qsearch<PV>(-beta, -alpha, ply + 1, qply + 1);
    unmake(m, u);
    if (stop) return 0;
    if (s > best) {
      best = s;
      if (s > alpha) {
        best_move = m;
        if (PV) {
          pv_[ply][ply] = m;
          std::copy(pv_[ply + 1] + ply + 1, pv_[ply + 1] + pv_len_[ply + 1], pv_[ply] + ply + 1);
          pv_len_[ply] = std::max(pv_len_[ply + 1], ply + 1);
        }
        if (s >= beta) break;
        alpha = s;
      }
    }
  }
  if (params.QsChk && qply == 0 && !in_check && best < beta && best > -VALUE_MATE_BOUND) {  // a few safe quiet checks at the first quiescence ply
    MoveList quiet;
    generate_quiet_nocheck(pos_, quiet, pos_.absolute_pins(pos_.side));
    int tried = 0;
    for (int i = 0; i < quiet.n && tried < params.QsChk; ++i) {
      const Move m = quiet.m[i];
      if (m.is_promo() || !pos_.gives_check(m) || !see_ge(pos_, m, 0)) continue;
      ++tried; ++moves;
      Undo u;
      make(ss, m, u);
      const int s = -qsearch<PV>(-beta, -alpha, ply + 1, 1);
      unmake(m, u);
      if (stop) return 0;
      if (s <= best) continue;
      best = s;
      if (s <= alpha) continue;
      best_move = m;
      if (PV) {
        pv_[ply][ply] = m;
        std::copy(pv_[ply + 1] + ply + 1, pv_[ply + 1] + pv_len_[ply + 1], pv_[ply] + ply + 1);
        pv_len_[ply] = std::max(pv_len_[ply + 1], ply + 1);
      }
      if (s >= beta) break;
      alpha = s;
    }
  }
  if (!in_check && moves == 0 && !has_legal_move(pos_, 0)) return 0;  // stalemate
  if (best >= beta && !is_mate(best)) best = (3 * best + beta) / 4;
  tt.store(pos_.key(), std::uint8_t(pos_.halfmove), best_move, score_to_tt(best, ply), raw, 0, best >= beta ? BOUND_LOWER : BOUND_UPPER, tt_pv);
  return best;
}

// ------------------------------------------------------------------ main search
template <bool PV>
int Search::search(int depth, int alpha, int beta, int ply, bool cutnode) {
  if (depth <= 0) return qsearch<PV>(alpha, beta, ply);
  depth = std::min(depth, MAX_PLY - 1);
  ++nodes_;
  check_limits();
  if (stop) return 0;
  const bool root = ply == 0;
  Stack* ss = stack_ + ply;
  if (PV) { pv_len_[ply] = ply; seldepth_ = std::max(seldepth_, ply); }
  const bool in_check = ss->in_check = pos_.in_check();
  if (!root) {
    if (is_repetition(ply) || pos_.insufficient_material()) return draw_score();
    if (pos_.halfmove >= 100) return in_check && !has_legal_move(pos_, 1) ? -VALUE_MATE + ply : 0;
    if (ply >= MAX_PLY) return in_check ? (has_legal_move(pos_, 1) ? 0 : -VALUE_MATE + ply) : static_eval();
    alpha = std::max(alpha, -VALUE_MATE + ply);  // mate distance pruning
    beta = std::min(beta, VALUE_MATE - ply - 1);
    if (alpha >= beta) return alpha;
#ifdef BT_CHECK_REPEAT  // compare with playing every legal move
    {
      MoveList all; generate_legal(pos_, all); bool found = false; const int n = int(keys_.size()), limit = std::min({pos_.halfmove, n - 1, ply});
      for (Move m : all) { Undo u; pos_.make(m, u); for (int i = 3; i <= limit; i += 2) found |= pos_.key() == keys_[std::size_t(n - 1 - i)]; pos_.unmake(m, u); }
      static long tests = 0, hits = 0; const bool fast = pos_.halfmove >= 3 && can_repeat(ply); ++tests; hits += found;
      if (fast != found) { std::fprintf(stderr, "MISMATCH %d %d\n", fast, found); std::abort(); }
      if (tests % 20000 == 0) std::fprintf(stderr, "repeat check %ld hits %ld\n", tests, hits);
    }
#endif
    if (params.RepUp && alpha < draw_score() && pos_.halfmove >= 3 && can_repeat(ply)) {  // at least a draw is in hand
      alpha = draw_score();
      if (alpha >= beta) return alpha;
    }
  }
  const Color us = pos_.side;
  const Move excluded = ss->excluded;
  const bool has_excl = !(excluded == Move());
  (ss + 1)->excluded = Move();
  (ss + 2)->cutoffs = 0;
  (ss + 2)->killer = Move();
  const Stack* prev = ss - 1;
  const bool prev_null = prev->move == Move();
  const bool prev_quiet = !prev_null && !prev->move.is_capture() && !prev->move.is_promo();

  TTEntry e;
  const bool hit = ss->tt_hit = !has_excl && tt.probe(pos_.key(), std::uint8_t(pos_.halfmove), e);
  Move tt_move = root && !(root_pv_move_ == Move()) ? root_pv_move_ : hit ? e.tt_move() : Move();
  const int tt_score = hit ? score_from_tt(e.score, ply) : 0;
  if (!has_excl) ss->tt_pv = PV || (hit && e.pv);
  const bool tt_capt = !(tt_move == Move()) && (tt_move.is_capture() || tt_move.is_promo());

  const Threats th = threats_by(pos_, ~us);
  ss->threats = th.all;

  if (!PV && hit && (!params.TtCutNode || cutnode == (tt_score >= beta) || depth > 5) && e.depth > depth - (tt_score <= beta) && tt_mate_usable(e.score, pos_.halfmove) && pos_.halfmove < 90 &&
      (e.bound == BOUND_EXACT || (e.bound == BOUND_LOWER && tt_score >= beta) || (e.bound == BOUND_UPPER && tt_score <= alpha))) {
    if (tt_score >= beta && !(tt_move == Move()) && !tt_capt && !in_check && is_legal(pos_, tt_move))
      update_quiet(ss, tt_move, std::min(params.BonusMul * depth - params.BonusSub, params.BonusMax) / 2);
    return tt_score;
  }

  // Static evaluation, corrected by what earlier searches learned about similar positions.
  int raw = EVAL_NONE, eval = -VALUE_INF;
  bool improving = false, worsening = false;
  if (in_check) ss->eval = -VALUE_INF;
  else {
    if (has_excl) eval = ss->eval;
    else {
      ss->unc = 49;  // median; also used when the evaluation comes from the table
      raw = hit && e.eval != EVAL_NONE ? e.eval : static_eval(params.UncMrg | params.UncLmr ? &ss->unc : nullptr);
      if (params.UncDepth && hit && e.eval != EVAL_NONE && params.UncLmr && depth >= params.UncDepth) static_eval(&ss->unc);  // the table has no expected error: ask the net again where a reduction matters
#ifdef UNC_STAT
      if (depth >= 2) { unc_stat[0] += 1; unc_stat[1] += ss->unc; unc_stat[2] += ss->unc != 49; }
#endif
      eval = ss->eval = evaluate_corrected(raw, ply);
      if (!hit) tt.store(pos_.key(), std::uint8_t(pos_.halfmove), Move(), 0, raw, -6, BOUND_NONE, ss->tt_pv);
      else if (e.bound != BOUND_NONE && !is_mate(tt_score) && (e.bound == BOUND_EXACT || (e.bound == BOUND_LOWER) == (tt_score > eval))) eval = tt_score;
    }
    const int before = (ss - 2)->eval != -VALUE_INF ? (ss - 2)->eval : (ss - 4)->eval;
    improving = ply >= 2 && before != -VALUE_INF && ss->eval > before;
    worsening = ply >= 1 && prev->eval != -VALUE_INF && ss->eval > -prev->eval + 2;
    // The evaluation swing tells how good the opponent's quiet move was.
    if (!has_excl && prev_quiet && prev->eval != -VALUE_INF) {
      const int bonus = std::clamp(-params.EvalHist * (prev->eval + ss->eval), -900, 900);
      gravity(history_[~us][(prev->threats >> prev->move.from()) & 1][(prev->threats >> prev->move.to()) & 1][prev->move.v & 4095], bonus);
    }
  }

  // Uncertain evaluations get wider pruning margins, reliable ones narrower (1/64 units).
  const int uf = params.UncMrg && !in_check ? 64 + params.UncMrg * (ss->unc - 49) / 49 : 64;
  if (!in_check && !has_excl && !root) {
    // Hindsight: revise the reduction that led here once this node's evaluation is known.
    if (prev->reduction >= 3 && !worsening) ++depth;
    else if (params.HindDown && prev->reduction >= 1 && depth >= 2 && prev->eval != -VALUE_INF && ss->eval + prev->eval > 100) --depth;

    if (!PV && eval < alpha - params.RazorBase - params.RazorMul * depth * depth) {
      const int s = qsearch<false>(alpha, alpha + 1, ply);
      if (stop) return 0;
      if (s <= alpha) return s;
      ss->in_check = false;
      ss->threats = th.all;
    }
    // Reverse futility: far above beta at low depth.
    if (!ss->tt_pv && depth <= params.RfpDepth && eval >= beta && !is_mate(beta) && !is_mate(eval) && (tt_move == Move() || tt_capt) &&
        eval - std::max(params.RfpMargin * depth * uf / 64 - improving * params.RfpImproving - worsening * params.RfpWorse, 15) >= beta &&
        (pos_.has_non_pawn_material(us) || has_legal_move(pos_, 0)))
      return beta + (eval - beta) / 3;
    // Null move.
    if (!PV && !prev_null && (cutnode || !params.NmpCut) && eval >= beta && ss->eval >= beta - params.NmpDepthMul * depth + params.NmpMargin && depth >= 3 && !is_mate(beta) &&
        ply >= nmp_min_ply_ && pos_.has_non_pawn_material(us)) {
      const int r = params.NmpBase + depth / params.NmpDiv + std::min((eval - beta) / params.NmpEval, 3);
      Undo u;
      ss->move = Move();
      ss->piece = NO_PIECE;
      ss->reduction = 0;
      ss->cont = reinterpret_cast<std::int16_t(*)[64]>(cont_.data() + std::size_t(12) * 64 * 768);
      ev_.push_null();
      pos_.make_null(u);
      tt.prefetch(pos_.key());
      keys_.push_back(pos_.key());
      int s = -search<false>(depth - r, -beta, -beta + 1, ply + 1, !cutnode);
      keys_.pop_back();
      pos_.unmake_null(u);
      ev_.pop();
      if (stop) return 0;
      if (s >= beta) {
        if (is_mate(s)) s = beta;  // a mate found after passing is not proven
        if (nmp_min_ply_ || depth < 15) return s;
        nmp_min_ply_ = ply + 3 * (depth - r) / 4;
        const int v = search<false>(depth - r, beta - 1, beta, ply, false);
        nmp_min_ply_ = 0;
        if (stop) return 0;
        if (v >= beta) return s;
      }
    }
    improving |= ss->eval >= beta + 60;
  }
  // Without a hash move the ordering here is poor: search a ply less.
  if (!has_excl && (PV || cutnode) && depth >= (PV ? 5 : 6) && tt_move == Move()) --depth;

  // ProbCut: a capture whose reduced search stays well above beta is taken as a refutation.
  const int pc_beta = beta + params.PcMargin - improving * params.PcImproving;
  if (!PV && !in_check && !has_excl && depth >= 4 && !is_mate(beta) && !(hit && e.depth >= depth - 3 && tt_score < pc_beta)) {
    MovePicker mp(*this, ss, tt_capt ? tt_move : Move(), true, pc_beta - ss->eval);
    for (Move m; !((m = mp.next()) == Move());) {
      if (!see_ge(pos_, m, pc_beta - ss->eval)) continue;
      Undo u;
      ss->reduction = 0;
      make(ss, m, u);
      int s = -qsearch<false>(-pc_beta, -pc_beta + 1, ply + 1);
      if (s >= pc_beta && depth > 5) s = -search<false>(depth - 5, -pc_beta, -pc_beta + 1, ply + 1, !cutnode);
      unmake(m, u);
      if (stop) return 0;
      if (s >= pc_beta) {
        tt.store(pos_.key(), std::uint8_t(pos_.halfmove), m, score_to_tt(s, ply), raw, depth - 3, BOUND_LOWER, ss->tt_pv);
        return is_mate(s) ? s : s - (pc_beta - beta);
      }
    }
  }

  const auto ci = pos_.check_info();
  const int orig_alpha = alpha;
  int best = -VALUE_INF, moves = 0, n_quiet = 0, n_capt = 0;
  Move best_move, quiets[64], capts[32];
  MovePicker mp(*this, ss, tt_move, false, 0, &th);
  for (Move m; !((m = mp.next()) == Move());) {
    if (m == excluded) continue;
    if (root && !limits_.searchmoves.empty() && std::find(limits_.searchmoves.begin(), limits_.searchmoves.end(), m) == limits_.searchmoves.end()) continue;
    ++moves;
    const bool tactical = m.is_capture() || m.is_promo(), checks = pos_.gives_check(m, ci);
    const int pc = pos_.piece_on(m.from());
    const int hist = tactical ? capture_history(m) : quiet_history(ss, m);
    int r = tactical ? params.LmrCaptBase + red_capt_[std::min(depth, 255)] * red_capt_[std::min(moves, 255)] / 1024
                     : params.LmrBase + red_quiet_[std::min(depth, 255)] * red_quiet_[std::min(moves, 255)] / 1024;
    if (!improving) r += params.LmrImproving;

    // Shallow pruning.
    if (!root && best > -VALUE_MATE_BOUND && pos_.has_non_pawn_material(us)) {
      if (moves >= (params.LmpBase + depth * depth * params.LmpMul / 100) / (improving ? 1 : 2)) mp.skip_quiets = true;
      const int d = std::max(depth - 1 - r / 1024, 0);
      if (tactical) {
        if (!checks && !in_check && d <= 6 && !m.is_promo()) {
          const int victim = m.flags() == EP_CAPTURE ? PIECE_VALUE[PAWN] : PIECE_VALUE[type_of(pos_.piece_on(m.to()))];
          if (ss->eval + (params.CaptFutBase + params.CaptFutMul * d) * uf / 64 + victim + hist / 64 <= alpha) continue;
        }
        if (!see_ge(pos_, m, -params.SeeCapt * depth - hist / 64)) continue;
      } else {
        if (hist < -params.HistPruneMul * depth) continue;
        const int fd = std::max(d + (params.HistFut ? hist / 12000 : 0), 0);
        if (!in_check && !checks && fd <= params.FutDepth) {
          const int fv = ss->eval + (params.FutBase + params.FutMul * fd) * uf / 64 + hist * params.FutHist / 16384 / 2;
          if (fv <= alpha) { if (!is_mate(best)) best = std::max(best, std::min(fv, alpha)); continue; }
        }
        if (!see_ge(pos_, m, -params.SeeQuiet * fd * fd)) continue;
      }
    }

    // Singular extension: search the hash move deeper if every alternative fails clearly below its score.
    int ext = 0;
    if (!root && !has_excl && ply < 2 * root_depth_ && m == tt_move && hit && depth >= params.SeDepth && e.depth >= depth - 3 && (e.bound & BOUND_LOWER) && !is_mate(tt_score)) {
      const int sbeta = tt_score - (params.SeMargin * (1 + (ss->tt_pv && !PV))) * depth / 100;
      ss->excluded = m;
      const int s = search<false>((depth - 1) / 2, sbeta - 1, sbeta, ply, cutnode);
      ss->excluded = Move();
      ss->threats = th.all;
      if (stop) return 0;
      if (s < sbeta) ext = 1 + (!PV && s < sbeta - params.SeDouble) + (!PV && !tt_capt && s < sbeta - params.SeTriple);
      else if (s >= beta && !is_mate(s)) return s;  // several moves refute this node
      else if (tt_score >= beta) ext = -params.SeNeg;
      else if (cutnode) ext = -2;
    }

    const std::uint64_t before = nodes_;
    Undo u;
    make(ss, m, u);
    int new_depth = depth - 1 + ext, s = 0;
    if (depth >= 2 && moves > 1 + root) {
      if (ss->tt_pv) r -= params.LmrTtPv;
      if (PV) r -= params.LmrPv;
      if (cutnode) r += params.LmrCut;
      if (tt_capt && !tactical) r += params.LmrTtCapt;
      if ((ss + 1)->cutoffs > 3) r += params.LmrCutoffs;
      if (checks) r -= params.LmrCheck;
      if (m == ss->killer) r -= params.LmrKiller;
      if (params.LmrCorr && !in_check) r -= std::abs(ss->corr) * params.LmrCorr;
      if (params.UncLmr && !in_check) r -= (ss->unc - 49) * params.UncLmr;
      if (params.LmrLearn) r -= lmr_learn_[pc][m.to()] * params.LmrLearn / 64;
      if (params.LmrAll && !PV && !cutnode) r += r / (depth + 1);
      r -= hist * 1024 / (tactical ? params.LmrCaptHist : params.LmrHist);
      const int d = std::clamp(new_depth - (r + 512) / 1024, 1, std::max(new_depth, 1) + (PV ? 1 : 0));
      ss->reduction = new_depth - d;
      s = -search<false>(d, -alpha - 1, -alpha, ply + 1, true);
      ss->reduction = 0;
      if (s > alpha && d < new_depth && !stop) {
        new_depth += (s > best + params.LmrDeeper + 2 * new_depth) - (s < best + params.LmrShallower);
        if (d < new_depth) {
          s = -search<false>(new_depth, -alpha - 1, -alpha, ply + 1, !cutnode);
          if (params.LmrLearn && !stop) gravity(lmr_learn_[pc][m.to()], s > alpha ? 400 : -400);
        }
        if (!tactical && (s <= alpha || s >= beta)) update_cont(ss, pc, m.to(), s <= alpha ? -std::min(params.MalusMul * new_depth, params.MalusMax) : std::min(params.BonusMul * new_depth, params.BonusMax));
      }
    } else if (!PV || moves > 1) {
      ss->reduction = 0;
      s = -search<false>(new_depth, -alpha - 1, -alpha, ply + 1, !cutnode);
    }
    if (PV && (moves == 1 || s > alpha) && !stop) {
      ss->reduction = 0;
      s = -search<true>(new_depth, -beta, -alpha, ply + 1, false);
    }
    unmake(m, u);
    if (stop) return 0;
    if (root) root_nodes_[m.v & 4095] += nodes_ - before;

    if (s > best) {
      best = s;
      if (s > alpha) {
        best_move = m;
        if (PV) {
          pv_[ply][ply] = m;
          std::copy(pv_[ply + 1] + ply + 1, pv_[ply + 1] + pv_len_[ply + 1], pv_[ply] + ply + 1);
          pv_len_[ply] = std::max(pv_len_[ply + 1], ply + 1);
        }
        if (s >= beta) { ss->cutoffs += ext < 2; break; }
        if (params.AlphaDec && depth > 2 && depth < 12 && !is_mate(s)) --depth;  // the remaining moves only need to be shown worse
        alpha = s;
      }
    }
    if (!(m == best_move)) {
      if (tactical) { if (n_capt < 32) capts[n_capt++] = m; }
      else if (n_quiet < 64) quiets[n_quiet++] = m;
    }
  }

  if (moves == 0) return has_excl ? alpha : in_check ? -VALUE_MATE + ply : 0;
  if (best >= beta && !is_mate(best) && !is_mate(beta)) best = (best * depth + beta) / (depth + 1);

  if (!(best_move == Move())) {
    const int d = depth + (best >= beta + 60);
    const int bonus = std::min(params.BonusMul * d - params.BonusSub, params.BonusMax), malus = std::min(params.MalusMul * d - params.MalusSub, params.MalusMax);
    if (!best_move.is_capture() && !best_move.is_promo()) {
      ss->killer = best_move;
      update_quiet(ss, best_move, bonus);
      for (int i = 0; i < n_quiet; ++i) update_quiet(ss, quiets[i], -malus);
    } else gravity(capture_history(best_move), bonus);
    for (int i = 0; i < n_capt; ++i) gravity(capture_history(capts[i]), -malus);
  } else if (prev_quiet && !root) {  // every move failed low: the opponent's quiet move was good
    const int bonus = std::min(params.BonusMul * depth - params.BonusSub, params.BonusMax) / 2;
    update_cont(ss - 1, prev->piece, prev->move.to(), bonus);
    gravity(history_[~us][(prev->threats >> prev->move.from()) & 1][(prev->threats >> prev->move.to()) & 1][prev->move.v & 4095], bonus);
  }

  const Bound b = best >= beta ? BOUND_LOWER : PV && best > orig_alpha ? BOUND_EXACT : BOUND_UPPER;
  const bool restricted = root && !limits_.searchmoves.empty();
  if (!has_excl && !restricted) {
    tt.store(pos_.key(), std::uint8_t(pos_.halfmove), best_move, score_to_tt(best, ply), raw, depth, b, ss->tt_pv);
    if (!in_check && !is_mate(best) && !(!(best_move == Move()) && (best_move.is_capture() || best_move.is_promo())) && !(b == BOUND_LOWER && best <= ss->eval) &&
        !(b == BOUND_UPPER && best >= ss->eval))
      update_correction(ply, best - ss->eval, depth);
  }
  return best;
}

// ------------------------------------------------------------------ iterative deepening
SearchResult Search::run(const Position& pos, const std::vector<U64>& history, const Limits& limits, InfoFn info, bool clock_prepared) {
  if (!clock_prepared) prepare_clock(limits.ponder);
  start_tp_ = std::chrono::steady_clock::now();
  pos_ = pos;
  ev_.reset(pos_);
  limits_ = limits;
  keys_ = history;
  keys_.reserve(history.size() + MAX_PLY + 8);
  keys_.push_back(pos_.key());
  nodes_ = 0;
  nmp_min_ply_ = 0;
  std::memset(low_ply_, 0, sizeof low_ply_);
  for (Stack& s : stack_storage_) {
    s = Stack{};
    s.cont = reinterpret_cast<std::int16_t(*)[64]>(cont_.data() + std::size_t(12) * 64 * 768);
    s.eval = -VALUE_INF;
  }
  if (!helper_id_) tt.new_search();

  soft_ms_ = hard_ms_ = -1;
  const int overhead = std::max(0, limits.move_overhead);
  if (limits.movetime >= 0) soft_ms_ = hard_ms_ = std::max(1, limits.movetime - overhead);
  else if (!limits.infinite && limits.time[pos.side] >= 0) {
    const std::int64_t inc = limits.inc[pos.side], avail = std::max<std::int64_t>(1, limits.time[pos.side] - overhead);
    const std::int64_t div = limits.movestogo > 0 ? std::min(limits.movestogo + 1, params.TmDiv) : params.TmDiv;
    const std::int64_t base = avail / div + inc * params.TmInc / 100;
    const std::int64_t cap = limits.movestogo == 1 ? avail * 9 / 10 : avail * 7 / 10;
    hard_ms_ = std::max<std::int64_t>(1, std::min(cap, base * params.TmMax / 100));
    soft_ms_ = std::max<std::int64_t>(1, std::min(base, hard_ms_));
  }
  clock_check_mask_ = hard_ms_ <= 50 ? 63 : hard_ms_ <= 250 ? 255 : 1023;

  SearchResult res;
  MoveList root;
  generate_legal(pos_, root);
  if (root.n == 0) return res;  // mate or stalemate: no move
  auto allowed = [&](Move m) { return limits.searchmoves.empty() || std::find(limits.searchmoves.begin(), limits.searchmoves.end(), m) != limits.searchmoves.end(); };
  res.best = root.m[0];
  for (Move m : root) if (allowed(m)) { res.best = m; break; }
  TTEntry fallback;  // when even depth one does not finish, prefer a known hash move
  if (tt.probe(pos_.key(), std::uint8_t(pos_.halfmove), fallback))
    for (Move m : root) if (m == fallback.tt_move() && allowed(m)) { res.best = m; break; }

  int max_depth = std::clamp(limits.depth, 1, MAX_PLY - 1);
  if (limits.mate > 0) max_depth = std::min(max_depth, 2 * limits.mate + 1);
  root_pv_move_ = Move();
  first_iteration_done_ = false;
  std::fill(std::begin(root_nodes_), std::end(root_nodes_), std::uint64_t(0));
  int stable = 0, average = 0, previous = 0;
  Move last_best;
  std::vector<Move> done_pv;

  for (int depth = 1; depth <= max_depth; ++depth) {
    if (helper_id_ && depth > 1 && (depth + helper_id_) % 3 == 0) continue;  // helpers spread over neighbouring depths
    if (stop || (hard_ms_ >= 0 && !pondering && elapsed_ms() >= hard_ms_)) break;
    seldepth_ = 0;
    root_depth_ = depth;
    int delta = params.AspDelta + average * average / 30000, alpha = -VALUE_INF, beta = VALUE_INF, score = 0, fail_high = 0;
    if (depth >= 4 && !is_mate(res.score)) {
      alpha = std::max(res.score - delta, -VALUE_INF);
      beta = std::min(res.score + delta, VALUE_INF);
    }
    bool failed_low = false;
    while (true) {
      score = search<true>(std::max(1, depth - fail_high), alpha, beta, 0, false);
      if (stop) break;
      if (score <= alpha) {
        beta = (alpha + beta) / 2;
        alpha = std::max(score - delta, -VALUE_INF);
        fail_high = 0;
        failed_low = true;
      } else if (score >= beta) {
        beta = std::min(score + delta, VALUE_INF);
        if (pv_len_[0] > 0) {
          root_pv_move_ = pv_[0][0];
          // The re-search clears the line: without this a better move is forgotten if time runs out before its confirmation.
          if (params.FhKeep && !(root_pv_move_ == res.best)) { res.best = root_pv_move_; done_pv.assign(pv_[0], pv_[0] + pv_len_[0]); res.stale = true; }
        }
        fail_high = std::min(fail_high + 1, 3);
      } else break;
      delta += delta / 2;
      if (delta > 600) alpha = -VALUE_INF, beta = VALUE_INF;
    }
    if (stop) {
      res.stale |= failed_low || (pv_len_[0] > 0 && !(pv_[0][0] == res.best)) || !(root_pv_move_ == res.best);
      // Unfinished iteration: a move that already raised alpha is better than the last completed one.
      if (pv_len_[0] > 0 && !(pv_[0][0] == res.best && !done_pv.empty())) {
        res.best = pv_[0][0];
        done_pv.assign(pv_[0], pv_[0] + pv_len_[0]);
        if (info) {
          std::string line = "info depth " + std::to_string(depth) + " score " + format_score(res.score) + " nodes " + std::to_string(nodes_) + " time " + std::to_string(elapsed_ms()) + " pv";
          for (Move m : done_pv) line += " " + m.str();
          info(line);
        }
      }
      break;
    }
    first_iteration_done_ = true;
    if (pv_len_[0] > 0) {
      done_pv.assign(pv_[0], pv_[0] + pv_len_[0]);
      res.best = root_pv_move_ = done_pv[0];
      res.score = score;
      res.depth = depth;
      res.stale = false;
    }
    average = depth == 1 ? score : (average + score) / 2;
    const std::int64_t ms = elapsed_ms();
    if (info) {
      std::string line = "info depth " + std::to_string(depth) + " seldepth " + std::to_string(seldepth_) + " score " + format_score(res.score) + " nodes " + std::to_string(nodes_) +
                         " nps " + std::to_string(nps()) + " hashfull " + std::to_string(tt.hashfull()) + " time " + std::to_string(ms) + " pv";
      for (Move m : done_pv) line += " " + m.str();
      info(line);
    }
    if ((limits_.nodes && nodes_ >= limits_.nodes) || (limits_.soft_nodes && nodes_ >= limits_.soft_nodes)) break;
    if (limits.mate > 0 && res.score >= VALUE_MATE - 2 * limits.mate) break;
    stable = res.best == last_best ? stable + 1 : 0;
    last_best = res.best;
    const int drop = depth > 5 ? previous - res.score : 0;
    previous = depth <= 5 ? res.score : (2 * previous + res.score) / 3;
    if (soft_ms_ >= 0 && !pondering) {
      if (root.n == 1 || (is_mate(res.score) && depth > 2 * (VALUE_MATE - std::abs(res.score)))) break;
      if (limits.movetime < 0) {
        static constexpr double STAB[] = {1.9, 1.35, 1.1, 0.95, 0.85, 0.78};
        const double frac = nodes_ ? double(root_nodes_[res.best.v & 4095]) / double(nodes_) : 0.5;
        double scale = params.TmNode / 100.0 - params.TmNodeMul / 100.0 * frac + 0.25;
        scale *= 1.0 + (STAB[std::min(stable, 5)] - 1.0) * params.TmStable / 100.0;
        scale *= std::clamp(1.0 + drop * 0.012, 0.8, 1.5);
        // `drop` only sees changes inside this search; TmPrev also compares with the previous move of the game.
        if (params.TmPrev && last_score_ != -VALUE_INF && !is_mate(last_score_) && !is_mate(res.score)) scale *= std::clamp(1.0 + (last_score_ - res.score) * params.TmPrev / 10000.0, 0.85, 1.6);
        if (depth >= 6 && double(ms) >= double(soft_ms_) * scale) break;
        if (depth < 6 && ms >= soft_ms_) break;
      }
    }
  }
  res.nodes = nodes_;
  if (res.depth > 0) last_score_ = res.score;
  if (!done_pv.empty() && done_pv[0] == res.best) res.pv = done_pv;
  else res.pv = {res.best};
  if (res.pv.size() > 1) res.ponder = res.pv[1];
  return res;
}
}  // namespace bt
