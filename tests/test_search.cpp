// Search, evaluation and draw-rule tests. Expected results for the tactical positions were
// cross-checked with Stockfish 16 (depth 20) via python-chess; see docs/test-logs/v0.2.
#include <chrono>
#include <algorithm>
#include <cstdio>
#include <string>
#include <thread>
#include <random>
#include <vector>
#include "eval.hpp"
#include "search.hpp"
#include "see.hpp"
using namespace bt;

static int fails = 0;
static void check(bool ok, const std::string& what) {
  std::printf("%s %s\n", ok ? "ok  " : "FAIL", what.c_str());
  if (!ok) ++fails;
}

static SearchResult search_fen(const std::string& fen, int depth, std::vector<std::string> moves = {}) {
  Position p;
  if (!p.set_fen(fen)) { check(false, "bad test FEN " + fen); return {}; }
  std::vector<U64> hist;
  for (auto& s : moves) {
    Move m = parse_uci_move(p, s);
    if (m == Move()) { check(false, "bad test move " + s); return {}; }
    hist.push_back(p.key());
    Undo u;
    p.make(m, u);
  }
  Search search;
  Limits lim;
  lim.depth = depth;
  return search.run(p, hist, lim);
}

// Walks the tree and checks the incremental Zobrist key against a full recomputation.
static bool keys_consistent(Position& p, int depth) {
  if (p.key() != p.compute_key()) return false;
  if (depth == 0) return true;
  MoveList l;
  generate_legal(p, l);
  for (Move m : l) {
    Undo u;
    p.make(m, u);
    bool ok = keys_consistent(p, depth - 1);
    p.unmake(m, u);
    if (!ok || p.key() != p.compute_key()) return false;
  }
  return true;
}

// Test access is intentionally confined to the test translation unit.
namespace bt {
struct SearchTestAccess {
  static bool staged_fixed_node_suite(int& compared) {
    // Deterministic 100-position suite, stratified by random-walk length from the
    // initial position to cover opening through late-game material distributions.
    static constexpr int TARGET_PLIES[] = {0, 4, 8, 16, 24, 32, 48, 64, 80, 100};
    std::mt19937 rng(0xB7122026u);
    std::vector<Position> positions;
    positions.reserve(100);
    int attempts = 0;
    while (positions.size() < 100 && attempts < 4000) {
      const int target = TARGET_PLIES[(attempts / 10) % 10];
      ++attempts;
      Position p;
      if (!p.set_fen(Position::START_FEN)) return false;
      for (int ply = 0; ply < target; ++ply) {
        MoveList legal;
        generate_legal(p, legal);
        if (legal.n == 0) break;
        std::uniform_int_distribution<int> pick(0, legal.n - 1);
        Undo u;
        p.make(legal.m[pick(rng)], u);
      }
      MoveList terminal_check;
      generate_legal(p, terminal_check);
      if (terminal_check.n == 0) continue;  // terminal cases have separate tests, not a zero-node parity sample
      const U64 key = p.key();
      if (std::none_of(positions.begin(), positions.end(),
                       [key](const Position& q) { return q.key() == key; }))
        positions.push_back(p);
    }
    compared = 0;
    if (positions.size() != 100) return false;

    Search eager(1), staged(1);
    staged.params.staged_picker = 1;
    staged.apply_params();
    Limits lim;
    lim.nodes = 12000;
    for (const Position& p : positions) {
      eager.clear();
      staged.clear();
      eager.stop = false;
      staged.stop = false;
      const SearchResult a = eager.run(p, {}, lim);
      const SearchResult b = staged.run(p, {}, lim);
      if (a.nodes == 0 || b.nodes == 0 ||
          a.best != b.best || a.score != b.score || a.depth != b.depth ||
          a.nodes != b.nodes || a.pv != b.pv)
        return false;
      ++compared;
    }
    return compared == 100;
  }

  static bool staged_singular_case(bool staged, std::uint64_t& nodes, std::uint64_t& singular,
                                    std::uint64_t& killer_mutations, int& score, std::vector<Move>& pv) {
    Position p;
    if (!p.set_fen("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1")) return false;
    const Move tt_move = parse_uci_move(p, "e7e5");
    const Move k0 = parse_uci_move(p, "d7d6");
    const Move k1 = parse_uci_move(p, "a7a6");
    if (tt_move == Move() || k0 == Move() || k1 == Move()) return false;
    MoveList legal;
    generate_legal(p, legal);
    auto is_legal = [&](Move m) {
      for (Move x : legal) if (x == m) return true;
      return false;
    };
    if (!is_legal(tt_move) || !is_legal(k0) || !is_legal(k1)) return false;

    Search s(1);
    s.params.staged_picker = staged ? 1 : 0;
    s.params.singular = 1;
    s.params.se_depth = 4;
    s.params.rfp_max_depth = 0;
    s.params.futility = 0;
    s.params.see_prune = 0;
    s.params.probcut = 0;
    s.params.lmp = 0;
    s.params.iir = 0;
    s.params.nmp_min_depth = 99;
    s.apply_params();
    s.pos_ = p;
    s.keys_.push_back(p.key());
    s.root_index_ = 0;
    s.killers_[1][0] = k0;
    s.killers_[1][1] = k1;
    s.tt.store(p.key(), std::uint8_t(p.halfmove), tt_move, score_to_tt(0, 1), 12, BOUND_EXACT);
    s.stop = false;
    s.limits_.nodes = 100000;
    s.first_iteration_done_ = true;  // make the direct negamax probe bounded at exactly 100k nodes
    score = s.negamax(8, -VALUE_INF, VALUE_INF, 1, 0);
    nodes = s.nodes_;
    singular = s.singular_verifications_;
    killer_mutations = s.singular_killer_mutations_;
    pv.assign(s.pv_[1], s.pv_[1] + s.pv_len_[1]);
    return true;
  }

  static bool staged_priority_uses_node_entry_killers() {
    Position p;
    if (!p.set_fen("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1")) return false;
    const Move first = parse_uci_move(p, "e7e5");
    const Move killer0_at_entry = parse_uci_move(p, "d7d6");
    const Move killer1_at_entry = parse_uci_move(p, "a7a6");
    const Move later_quiet = parse_uci_move(p, "g8f6");
    if (first == Move() || killer0_at_entry == Move() || killer1_at_entry == Move() || later_quiet == Move()) return false;
    Move eager[4] = {first, killer0_at_entry, killer1_at_entry, later_quiet};
    Move staged[4] = {first, killer0_at_entry, killer1_at_entry, later_quiet};
    int eager_scores[4] = {1 << 30, 1 << 22, (1 << 22) - 1, 0};
    int staged_scores[4] = {1 << 30, 1 << 22, (1 << 22) - 1, 0};
    const int prefix_min = eager_scores[2];
    const int tail_max = eager_scores[3];
    if (!detail::staged_prefix_strictly_dominates(prefix_min, tail_max)) return false;
    Move live_killer0 = killer0_at_entry, live_killer1 = killer1_at_entry;
    for (int i = 0; i < 4; ++i) {
      int best = i;
      for (int j = i + 1; j < 4; ++j)
        if (eager_scores[j] > eager_scores[best]) best = j;
      std::swap(eager[i], eager[best]);
      std::swap(eager_scores[i], eager_scores[best]);
      detail::pick_staged_prefix(staged, staged_scores, 4, i, [&](Move m) {
        return detail::staged_priority(m, first, killer0_at_entry, killer1_at_entry);
      });
      if (!(eager[i] == staged[i]) || eager_scores[i] != staged_scores[i]) return false;
      if (i == 0) {
        // Model a singular-verification cutoff mutating the live pair after the node-entry snapshot.
        live_killer0 = later_quiet;
        live_killer1 = first;
      }
    }
    return live_killer0 == later_quiet && live_killer1 == first &&
           detail::staged_priority(killer0_at_entry, first, killer0_at_entry, killer1_at_entry) &&
           !detail::staged_priority(later_quiet, first, killer0_at_entry, killer1_at_entry);
  }

  static bool staged_capture_promotion_parity() {
    Position p;
    if (!p.set_fen("1r5k/P7/8/8/8/8/7p/K7 w - - 0 1")) return false;
    const Move quiet = parse_uci_move(p, "a1a2");
    const Move capture_promotion = parse_uci_move(p, "a7b8q");
    if (quiet == Move() || capture_promotion == Move()) return false;
    Search eager(1), staged(1);
    eager.history_[p.side][quiet.from()][quiet.to()] = 16000;
    staged.history_[p.side][quiet.from()][quiet.to()] = 16000;
    staged.params.staged_picker = 1;
    staged.apply_params();
    Limits lim;
    lim.nodes = 12000;
    eager.stop = false;
    staged.stop = false;
    const SearchResult a = eager.run(p, {}, lim);
    const SearchResult b = staged.run(p, {}, lim);
    return a.nodes > 0 && b.nodes > 0 && a.best == b.best && a.score == b.score &&
           a.depth == b.depth && a.nodes == b.nodes && a.pv == b.pv;
  }


  static bool staged_qsearch_evasion_parity() {
    Position p;
    if (!p.set_fen("4r1k1/8/8/8/8/8/8/4K2R w - - 0 1") || !p.in_check()) return false;
    MoveList legal;
    generate_legal(p, legal);
    if (legal.n < 2) return false;
    Search eager(1), staged(1);
    staged.params.staged_picker = 1;
    staged.apply_params();
    eager.pos_ = staged.pos_ = p;
    eager.keys_.push_back(p.key());
    staged.keys_.push_back(p.key());
    eager.stop = staged.stop = false;
    const int a = eager.qsearch(-VALUE_INF, VALUE_INF, 0, -1);
    const int b = staged.qsearch(-VALUE_INF, VALUE_INF, 0, -1);
    return a == b && eager.nodes_ == staged.nodes_ && eager.stop == false && staged.stop == false;
  }

  static bool staged_underpromotion_parity() {
    Position p;
    if (!p.set_fen("4k3/P7/8/8/8/8/8/4K3 w - - 0 1")) return false;
    MoveList legal;
    generate_legal(p, legal);
    int promotions = 0;
    for (Move m : legal) promotions += m.is_promo();
    if (promotions != 4) return false;
    Search eager(1), staged(1);
    staged.params.staged_picker = 1;
    staged.apply_params();
    Limits lim; lim.nodes = 12000;
    eager.stop = staged.stop = false;
    const SearchResult a = eager.run(p, {}, lim);
    const SearchResult b = staged.run(p, {}, lim);
    return a.nodes > 0 && b.nodes > 0 && a.best == b.best && a.score == b.score &&
           a.depth == b.depth && a.nodes == b.nodes && a.pv == b.pv;
  }

  static bool max_ply_terminal(const std::string& fen, bool qsearch, int& score) {
    Search s;
    if (!s.pos_.set_fen(fen)) return false;
    s.keys_.push_back(s.pos_.key());
    s.root_index_ = 0;
    s.stop = false;
    score = qsearch ? s.qsearch(-VALUE_INF, VALUE_INF, MAX_PLY, -1)
                    : s.negamax(1, -VALUE_INF, VALUE_INF, MAX_PLY, -1);
    return true;
  }

  static bool capture_score(int bad_order, int use_history, int stored_history,
                            int& result, bool& losing_see) {
    Search s;
    if (!s.pos_.set_fen("4r1k1/8/8/4p3/3Q4/8/8/4K3 w - - 0 1")) return false;
    s.params.bad_capt_order = bad_order;
    s.params.capt_hist = use_history;
    const Move target = parse_uci_move(s.pos_, "d4e5");
    if (target == Move()) return false;
    const int mover = s.pos_.piece_on(target.from());
    const int victim = type_of(s.pos_.piece_on(target.to()));
    s.capt_hist_[mover][target.to()][victim] = stored_history;
    MoveList moves;
    generate_legal(s.pos_, moves);
    int scores[256] = {};
    s.score_moves(moves, scores, 0, Move());
    for (int i = 0; i < moves.n; ++i) {
      if (moves.m[i] == target) {
        result = scores[i];
        losing_see = !see_ge(s.pos_, target, 0);
        return true;
      }
    }
    return false;
  }

  static bool low_ply_cutoff_update(int& score, int& learned) {
    Position p;
    if (!p.set_fen(Position::START_FEN)) return false;
    MoveList moves;
    generate_legal(p, moves);
    if (!moves.n) return false;
    const Move first = moves.m[0];
    Search s;
    s.pos_ = p;
    s.keys_.push_back(p.key());
    s.root_index_ = 0;
    s.params.low_ply_hist = 1;
    s.apply_params();
    s.params.hist_gravity = 0;
    s.params.rfp_max_depth = 0;
    s.params.futility = 0;
    s.params.see_prune = 0;
    s.params.singular = 0;
    s.params.probcut = 0;
    s.stop = false;
    score = s.negamax(1, -10001, -10000, 1, 0);
    const std::size_t idx = (((std::size_t(1) * 2 + std::size_t(WHITE)) * 64 + first.from()) * 64) + first.to();
    learned = s.low_ply_history_[idx];
    return true;
  }

  static bool pawn_history_order(bool enabled, int weight, int& score, bool& clears) {
    Search s;
    if (!s.pos_.set_fen(Position::START_FEN)) return false;
    s.params.pawn_hist = enabled ? 1 : 0;
    s.params.pawn_hist_weight = weight;
    s.apply_params();
    const Move target = parse_uci_move(s.pos_, "g1f3");
    if (target == Move()) return false;
    const int pt = type_of(s.pos_.piece_on(target.from()));
    if (enabled) s.pawn_history_[s.pawn_history_index(pt, target.to())] = 4000;
    MoveList moves;
    generate_legal(s.pos_, moves);
    int scores[256] = {};
    s.score_moves(moves, scores, 4, Move());  // all plies: no LowPlyHist overlap
    score = 0;
    for (int i = 0; i < moves.n; ++i) if (moves.m[i] == target) score = scores[i];
    s.clear();
    clears = s.pawn_history_.empty() ||
             std::all_of(s.pawn_history_.begin(), s.pawn_history_.end(), [](std::int16_t v) { return v == 0; });
    return true;
  }

  static std::size_t cont_history_storage(bool enabled) {
    Search s;
    s.params.cont_hist = enabled ? 1 : 0;
    s.apply_params();
    return s.cont_.size();
  }

  static bool cont4_history_storage(std::size_t& two, std::size_t& three,
                                    std::size_t& shrunk, int& four_ply_score) {
    Search s;
    s.params.cont_hist = 1;
    s.params.cont4 = 0;
    s.apply_params();
    two = s.cont_.size();
    s.params.cont4 = 1;
    s.apply_params();
    three = s.cont_.size();
    s.stack_piece_[1] = 1;
    s.stack_to_[1] = 12;
    s.stack_piece_[3] = NO_PIECE;
    s.stack_piece_[4] = NO_PIECE;
    const std::size_t idx = ((((std::size_t(2) * 12 + 1) * 64 + 12) * 12 + 2) * 64) + 20;
    s.cont_[idx] = 1234;
    four_ply_score = s.cont_score(4, 2, 20);
    s.params.cont4 = 0;
    s.apply_params();
    shrunk = s.cont_.size();
    return true;
  }


  static std::size_t corr_cont2_storage(bool corr, int mode, bool cont2) {
    Search s;
    s.params.corr_hist = corr ? 1 : 0;
    s.params.corr_hist_mode = mode;
    s.params.corr_cont2 = cont2 ? 1 : 0;
    s.apply_params();
    return s.corr_cont2_.size();
  }

  static std::size_t corr_cont2_toggle_off_storage() {
    Search s;
    s.params.corr_hist = 1;
    s.params.corr_cont2 = 1;
    s.apply_params();
    s.params.corr_cont2 = 0;
    s.apply_params();
    return s.corr_cont2_.size();
  }

  static bool optional_history_release(const std::string& kind, std::size_t& active,
                                       std::size_t& inactive, bool& reenabled_zero) {
    Search s;
    auto set_enabled = [&](bool enabled) {
      if (kind == "cont") s.params.cont_hist = enabled ? 1 : 0;
      else if (kind == "low") s.params.low_ply_hist = enabled ? 1 : 0;
      else if (kind == "pawn") s.params.pawn_hist = enabled ? 1 : 0;
    };
    if (kind != "cont" && kind != "low" && kind != "pawn") return false;
    auto size = [&]() {
      return kind == "cont" ? s.cont_.size()
           : kind == "low" ? s.low_ply_history_.size() : s.pawn_history_.size();
    };
    auto all_zero = [&]() {
      if (kind == "cont") return std::all_of(s.cont_.begin(), s.cont_.end(), [](std::int16_t v) { return v == 0; });
      if (kind == "low") return std::all_of(s.low_ply_history_.begin(), s.low_ply_history_.end(), [](std::int16_t v) { return v == 0; });
      return std::all_of(s.pawn_history_.begin(), s.pawn_history_.end(), [](std::int16_t v) { return v == 0; });
    };
    set_enabled(true);
    s.apply_params();
    active = size();
    set_enabled(false);
    s.apply_params();
    inactive = size();
    set_enabled(true);
    s.apply_params();
    reenabled_zero = size() == active && all_zero();
    return true;
  }

  static bool pawn_history_cutoff_update(int& score, int& learned) {
    Position p;
    if (!p.set_fen(Position::START_FEN)) return false;
    MoveList moves;
    generate_legal(p, moves);
    if (!moves.n) return false;
    const Move first = moves.m[0];
    Search s;
    s.pos_ = p;
    s.keys_.push_back(p.key());
    s.root_index_ = 0;
    s.params.pawn_hist = 1;
    s.apply_params();
    s.params.hist_gravity = 0;
    s.params.rfp_max_depth = 0;
    s.params.futility = 0;
    s.params.see_prune = 0;
    s.params.singular = 0;
    s.params.probcut = 0;
    s.stop = false;
    score = s.negamax(1, -10001, -10000, 1, 0);
    const int pt = type_of(p.piece_on(first.from()));
    learned = s.pawn_history_[s.pawn_history_index(pt, first.to())];
    return true;
  }

  static bool low_ply_order(bool enabled, int ply, int& score, bool& clears) {
    Search s;
    if (!s.pos_.set_fen(Position::START_FEN)) return false;
    s.params.low_ply_hist = enabled ? 1 : 0;
    s.apply_params();
    const Move target = parse_uci_move(s.pos_, "g1f3");
    if (target == Move()) return false;
    auto index = [&](int ply) {
      return (((std::size_t(ply) * 2 + std::size_t(WHITE)) * 64 + target.from()) * 64) + target.to();
    };
    if (enabled) {
      s.low_ply_history_[index(0)] = 4000;
      s.low_ply_history_[index(1)] = 2000;
    }
    MoveList moves;
    generate_legal(s.pos_, moves);
    int scores[256] = {};
    s.score_moves(moves, scores, ply, Move());
    score = 0;
    for (int i = 0; i < moves.n; ++i) if (moves.m[i] == target) score = scores[i];
    s.clear();
    clears = s.low_ply_history_.empty() ||
             (s.low_ply_history_[index(0)] == 0 && s.low_ply_history_[index(1)] == 0);
    return true;
  }

  static bool root_trace(bool enabled, int& lines, bool& fields_present) {
    Position p;
    if (!p.set_fen(Position::START_FEN)) return false;
    Search s;
    s.params.diag_root_trace = enabled ? 1 : 0;
    Limits lim;
    lim.depth = 1;
    std::vector<std::string> output;
    s.run(p, {}, lim, [&](const std::string& line) { output.push_back(line); });
    lines = 0;
    fields_present = true;
    for (const auto& line : output) if (line.find("info string btroot ") == 0) {
      ++lines;
      fields_present &= line.find(" rank ") != std::string::npos &&
                        line.find(" hist ") != std::string::npos &&
                        line.find(" raw_eval ") != std::string::npos &&
                        line.find(" base_eval ") != std::string::npos &&
                        line.find(" ttscore ") != std::string::npos &&
                        line.find(" ttmove ") != std::string::npos &&
                        line.find(" firstdepth ") != std::string::npos &&
                        line.find(" researches ") != std::string::npos &&
                        line.find(" nodes ") != std::string::npos;
    }
    fields_present &= lines <= 4096;
    return true;
  }

  static bool diag_no_lmr_searches(std::uint64_t& integer_nodes, std::uint64_t& fractional_nodes,
                                   bool& integer_reductions_available, bool& fractional_reductions_available,
                                   bool& no_lmr_parity) {
    Position p;
    if (!p.set_fen(Position::START_FEN)) return false;
    Limits lim;
    lim.depth = 6;
    Search integer_no_lmr, fractional_no_lmr;
    integer_no_lmr.params.diag_no_lmr = 1;
    fractional_no_lmr.params.diag_no_lmr = 1;
    fractional_no_lmr.params.lmr_frac = 1;
    integer_no_lmr.apply_params();
    fractional_no_lmr.apply_params();
    // At depth 5 / move index 3 both formulas request a positive reduction.
    // The full start-position search below has enough quiet moves to exercise these paths.
    integer_reductions_available = integer_no_lmr.lmr_[5][3] > 0;
    fractional_reductions_available = fractional_no_lmr.lmr16_[5][3] > 0;
    const SearchResult b = integer_no_lmr.run(p, {}, lim);
    const SearchResult c = fractional_no_lmr.run(p, {}, lim);
    integer_nodes = b.nodes;
    fractional_nodes = c.nodes;
    no_lmr_parity = b.best == c.best && b.score == c.score && b.depth == c.depth &&
                    b.nodes == c.nodes && b.pv == c.pv;
    return true;
  }

  static bool correction_sources(int mode, int& pawn_count, int& nonpawn_count, int& cont_count, bool& clears, int& score) {
    Search s;
    if (!s.pos_.set_fen("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")) return false;
    s.params.corr_hist = 1;
    s.params.corr_hist_mode = mode;
    const Move previous = parse_uci_move(s.pos_, "g1f3");
    if (previous == Move()) return false;
    s.stack_piece_[1] = s.pos_.piece_on(previous.from());
    s.stack_to_[1] = previous.to();
    s.update_correction(1, 32, 8);
    pawn_count = nonpawn_count = cont_count = 0;
    for (const auto& side : s.corr_pawn_) for (std::int16_t v : side) pawn_count += v != 0;
    for (const auto& side : s.corr_nonpawn_) for (const auto& colour : side)
      for (std::int16_t v : colour) nonpawn_count += v != 0;
    for (const auto& row : s.corr_cont_) for (std::int16_t v : row) cont_count += v != 0;
    score = s.correction(1);
    s.clear();
    clears = true;
    for (const auto& side : s.corr_pawn_) for (std::int16_t v : side) clears &= v == 0;
    for (const auto& side : s.corr_nonpawn_) for (const auto& colour : side)
      for (std::int16_t v : colour) clears &= v == 0;
    for (const auto& row : s.corr_cont_) for (std::int16_t v : row) clears &= v == 0;
    return true;
  }
};
}  // namespace bt

int main() {
  check(detail::staged_prefix_strictly_dominates(100, 99) &&
            !detail::staged_prefix_strictly_dominates(100, 100) &&
            !detail::staged_prefix_strictly_dominates(100, 101),
        "StagedPicker uses eager full selection on boundary ties or score overlap");
  {
    int baseline_moves[6] = {0, 1, 2, 3, 4, 5};
    int staged_moves[6] = {0, 1, 2, 3, 4, 5};
    int baseline_scores[6] = {10, 1, 10, 1, 20, 1};
    int staged_scores[6] = {10, 1, 10, 1, 20, 1};
    auto priority = [](int move) { return move % 2 == 0; };
    for (int i = 0; i < 6; ++i) {
      int best = i;
      for (int j = i + 1; j < 6; ++j)
        if (baseline_scores[j] > baseline_scores[best]) best = j;
      std::swap(baseline_moves[i], baseline_moves[best]);
      std::swap(baseline_scores[i], baseline_scores[best]);
      if (i < 3)
        detail::pick_staged_prefix(staged_moves, staged_scores, 6, i, priority);
      else {
        best = i;
        for (int j = i + 1; j < 6; ++j)
          if (staged_scores[j] > staged_scores[best]) best = j;
        std::swap(staged_moves[i], staged_moves[best]);
        std::swap(staged_scores[i], staged_scores[best]);
      }
    }
    bool same_order = true;
    for (int i = 0; i < 6; ++i) same_order &= baseline_moves[i] == staged_moves[i];
    check(same_order, "StagedPicker preserves original swap-selection tail order with interleaved ties");
  }
  Position staged_pos;
  check(staged_pos.set_fen(Position::START_FEN), "StagedPicker parity start position");
  Search eager_search, staged_search;
  staged_search.params.staged_picker = 1;
  staged_search.apply_params();
  Limits staged_limits;
  staged_limits.nodes = 12000;
  eager_search.stop = false;
  staged_search.stop = false;
  const auto eager_result = eager_search.run(staged_pos, {}, staged_limits);
  const auto staged_result = staged_search.run(staged_pos, {}, staged_limits);
  check(eager_result.nodes > 0 && staged_result.nodes > 0 &&
            eager_result.best == staged_result.best && eager_result.score == staged_result.score &&
            eager_result.depth == staged_result.depth && eager_result.nodes == staged_result.nodes &&
            eager_result.pv == staged_result.pv,
        "StagedPicker fixed-node search preserves best move, score, depth, nodes, and PV");
  check(staged_result.staged_quiet_scores_avoided == 0,
        "StagedPicker keeps quiet-score snapshot eager for exact History semantics");
  check(staged_result.staged_picker_comparisons_avoided > 0,
        "StagedPicker avoids selection comparisons while retaining eager score snapshot");
  int staged_positions = 0;
  check(SearchTestAccess::staged_fixed_node_suite(staged_positions),
        "StagedPicker fixed-node parity across 100 deterministic opening/middlegame/endgame positions (" +
            std::to_string(staged_positions) + " compared)");
  {
    std::uint64_t eager_nodes = 0, staged_nodes = 0;
    std::uint64_t eager_singular = 0, staged_singular = 0;
    std::uint64_t eager_killer_mutations = 0, staged_killer_mutations = 0;
    int eager_score = 0, staged_score = 0;
    std::vector<Move> eager_pv, staged_pv;
    const bool eager_ok = SearchTestAccess::staged_singular_case(
        false, eager_nodes, eager_singular, eager_killer_mutations, eager_score, eager_pv);
    const bool staged_ok = SearchTestAccess::staged_singular_case(
        true, staged_nodes, staged_singular, staged_killer_mutations, staged_score, staged_pv);
    check(eager_ok && staged_ok && eager_nodes >= 100000 && staged_nodes >= 100000 &&
              eager_singular > 0 && staged_singular > 0 &&
              eager_nodes == staged_nodes && eager_score == staged_score && eager_pv == staged_pv,
          "StagedPicker parity at 100k-node cap with exercised singular verification");
    check(SearchTestAccess::staged_priority_uses_node_entry_killers(),
          "StagedPicker prefix remains stable if singular verification mutates live killer pair");
  }
  check(SearchTestAccess::staged_capture_promotion_parity(),
        "StagedPicker preserves ordering when a high-history quiet competes with a capture-promotion");

  check(SearchTestAccess::staged_qsearch_evasion_parity(),
        "StagedPicker preserves QSearch ordering and result in a check-evasion node");
  check(SearchTestAccess::staged_underpromotion_parity(),
        "StagedPicker preserves all four quiet underpromotion candidates in the root list");

  const std::string terminal_mate_100 = "7k/6Q1/5K2/8/8/8/8/8 b - - 100 1";
  const std::string terminal_stalemate = "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1";
  const std::string nonterminal_100 = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 100 51";
  for (bool qsearch : {false, true}) {
    int score = 0;
    check(SearchTestAccess::max_ply_terminal(terminal_mate_100, qsearch, score) &&
              score == -VALUE_MATE + MAX_PLY,
          std::string(qsearch ? "qsearch" : "negamax") + " preserves mate precedence at MAX_PLY and rule-50 boundary");
    check(SearchTestAccess::max_ply_terminal(terminal_stalemate, qsearch, score) && score == 0,
          std::string(qsearch ? "qsearch" : "negamax") + " recognizes stalemate at MAX_PLY");
    check(SearchTestAccess::max_ply_terminal(nonterminal_100, qsearch, score) && score == 0,
          std::string(qsearch ? "qsearch" : "negamax") + " recognizes rule-50 draw at MAX_PLY");
  }
  int cutoff_score = 0, learned_low = 0;
  check(SearchTestAccess::low_ply_cutoff_update(cutoff_score, learned_low) &&
            cutoff_score > -10000 && learned_low > 0,
        "LowPlyHist learns a positive quiet cutoff through negamax");
  check(detail::bounded_history_update(16384, 1700, 16384) == 16384 &&
            detail::bounded_history_update(-16384, -1700, 16384) == -16384,
        "bounded history gravity update saturates without crossing its limit");
  constexpr std::size_t cont_table = std::size_t(12) * 64 * 12 * 64;
  check(SearchTestAccess::cont_history_storage(false) == 0,
        "ContHist=0 allocates no continuation history");
  check(SearchTestAccess::cont_history_storage(true) == 2 * cont_table,
        "ContHist defaults to exactly the 1/2-ply tables");
  std::size_t cont_two = 0, cont_three = 0, cont_shrunk = 0;
  int cont_four_score = 0;
  check(SearchTestAccess::cont4_history_storage(cont_two, cont_three, cont_shrunk, cont_four_score) &&
            cont_two == 2 * cont_table && cont_three == 3 * cont_table &&
            cont_shrunk == 2 * cont_table && cont_four_score == 1234,
        "ContHist4 allocates, uses, and releases its optional four-ply table");
  for (const std::string kind : {"cont", "low", "pawn"}) {
    std::size_t active = 0, inactive = 99;
    bool reenabled_zero = false;
    check(SearchTestAccess::optional_history_release(kind, active, inactive, reenabled_zero) &&
              active > 0 && inactive == 0 && reenabled_zero,
          kind + " history storage is released and reinitialized cleanly");
  }
  constexpr std::size_t corr_cont_table = std::size_t(12) * 64 * 12 * 64;
  check(SearchTestAccess::corr_cont2_storage(false, 0, true) == 0 &&
            SearchTestAccess::corr_cont2_storage(true, 1, true) == 0 &&
            SearchTestAccess::corr_cont2_storage(true, 0, false) == 0,
        "CorrCont2 storage is absent unless the source is active");
  check(SearchTestAccess::corr_cont2_storage(true, 0, true) == corr_cont_table,
        "active CorrCont2 allocates exactly one source table");
  check(SearchTestAccess::corr_cont2_toggle_off_storage() == 0,
        "disabling CorrCont2 releases its optional table");
  int pawn_off = -1, pawn_quarter = -1, pawn_full = -1;
  bool pawn_cleared = false;
  check(SearchTestAccess::pawn_history_order(false, 1, pawn_off, pawn_cleared) &&
            pawn_off == 0 && pawn_cleared,
        "PawnHist=0 preserves quiet ordering and clear behavior");
  check(SearchTestAccess::pawn_history_order(true, 1, pawn_quarter, pawn_cleared) &&
            pawn_quarter == 1000 && pawn_cleared,
        "PawnHist uses pawn/side/piece/destination with quarter weight");
  check(SearchTestAccess::pawn_history_order(true, 4, pawn_full, pawn_cleared) &&
            pawn_full == 4000 && pawn_cleared,
        "PawnHist weight is independently configurable");
  int pawn_cut_score = 0, pawn_learned = 0;
  check(SearchTestAccess::pawn_history_cutoff_update(pawn_cut_score, pawn_learned) &&
            pawn_cut_score > -10000 && pawn_learned > 0 && pawn_learned <= 16384,
        "PawnHist learns a bounded quiet cutoff through negamax");
  int low_off = -1, low_root = -1, low_ply1 = -1, low_deep = -1;
  bool low_cleared = false;
  check(SearchTestAccess::low_ply_order(false, 0, low_off, low_cleared) && low_off == 0 && low_cleared,
        "LowPlyHist=0 preserves quiet ordering and Search::clear resets its table");
  check(SearchTestAccess::low_ply_order(true, 0, low_root, low_cleared) && low_root == 4000 && low_cleared,
        "LowPlyHist adds the ply-0 entry to quiet ordering");
  check(SearchTestAccess::low_ply_order(true, 1, low_ply1, low_cleared) && low_ply1 == 2000 && low_cleared,
        "LowPlyHist uses the distinct ply-1 table");
  check(SearchTestAccess::low_ply_order(true, 2, low_deep, low_cleared) && low_deep == 0 && low_cleared,
        "LowPlyHist adds no table lookup from ply 2 onward");
  int trace_off_lines = -1, trace_on_lines = -1;
  bool trace_off_fields = false, trace_on_fields = false;
  check(SearchTestAccess::root_trace(false, trace_off_lines, trace_off_fields) && trace_off_lines == 0,
        "DiagRootTrace=0 emits no diagnostic lines");
  check(SearchTestAccess::root_trace(true, trace_on_lines, trace_on_fields) &&
            trace_on_lines > 0 && trace_on_fields,
        "DiagRootTrace=1 records root rank, history, searched depth, research count and node effort");
  check(detail::correction_exclusion_allows_update(false, false, false),
        "CorrExcl leaves ordinary correction updates enabled");
  check(!detail::correction_exclusion_allows_update(true, false, false),
        "the singular excluded node remains excluded for legacy parity");
  check(detail::correction_exclusion_allows_update(false, true, false),
        "CorrExcl=0 keeps legacy descendant learning behavior");
  check(!detail::correction_exclusion_allows_update(false, true, true),
        "CorrExcl=1 excludes correction updates in descendant nodes");
  std::uint64_t integer_no_lmr_nodes = 0, fractional_no_lmr_nodes = 0;
  bool integer_reductions_available = false, fractional_reductions_available = false;
  bool no_lmr_search_parity = false;
  check(SearchTestAccess::diag_no_lmr_searches(integer_no_lmr_nodes, fractional_no_lmr_nodes,
                                               integer_reductions_available, fractional_reductions_available,
                                               no_lmr_search_parity) &&
            integer_reductions_available && fractional_reductions_available &&
            no_lmr_search_parity && integer_no_lmr_nodes == fractional_no_lmr_nodes,
        "DiagNoLMR removes positive integer/fractional reductions and yields identical full-search results");
  check(detail::probcut_tt_suppresses(true, 5, 8, BOUND_UPPER, 199, 200) &&
            detail::probcut_tt_suppresses(true, 5, 8, BOUND_EXACT, 199, 200),
        "deep upper/exact TT values below ProbCut threshold can suppress the probe");
  check(!detail::probcut_tt_suppresses(true, 5, 8, BOUND_LOWER, 199, 200),
        "a low lower-bound TT value cannot suppress ProbCut");
  check(!detail::probcut_tt_suppresses(true, 4, 8, BOUND_UPPER, 199, 200) &&
            !detail::probcut_tt_suppresses(false, 5, 8, BOUND_EXACT, 199, 200) &&
            !detail::probcut_tt_suppresses(true, 5, 8, BOUND_UPPER, 200, 200),
        "ProbCut TT gate still runs for shallow, missing or threshold-reaching entries");
  check(detail::diagnostic_lmr_reduction(3, false) == 3,
        "DiagNoLMR finalizer preserves normal reductions when disabled");
  check(detail::diagnostic_lmr_reduction(3, true) == 0,
        "DiagNoLMR finalizer removes integer or fractional reduction when enabled");
  for (int raw : {0, 1, 2, 7}) {
    for (bool threat_lmr : {false, true}) for (bool threat_move : {false, true})
      for (bool root_cap : {false, true}) for (bool is_root : {false, true})
        check(detail::finalize_lmr_reduction(raw, threat_lmr, threat_move, root_cap, is_root, true) == 0,
              "DiagNoLMR clears every final reduction after threat/root modifiers");
  }
  check(detail::finalize_lmr_reduction(2, true, true, false, false, false) == 1 &&
            detail::finalize_lmr_reduction(1, true, true, false, false, false) == 1,
        "ThreatLMR reduces only a reduction of at least two");
  check(detail::finalize_lmr_reduction(4, false, false, true, true, false) == 1 &&
            detail::finalize_lmr_reduction(4, false, false, true, false, false) == 4,
        "GuardRootLMR caps only root reductions");

  // Root effort is keyed by the full promotion choice, not only from/to.
  const Move promo_n(48, 56, PROMO_N), promo_b(48, 56, PROMO_B);
  const Move promo_r(48, 56, PROMO_R), promo_q(48, 56, PROMO_Q);
  check(detail::root_effort_index(Move(48, 56, QUIET)) != detail::root_effort_index(promo_n) &&
            detail::root_effort_index(promo_n) != detail::root_effort_index(promo_b) &&
            detail::root_effort_index(promo_b) != detail::root_effort_index(promo_r) &&
            detail::root_effort_index(promo_r) != detail::root_effort_index(promo_q) &&
            detail::root_effort_index(promo_q) < detail::ROOT_EFFORT_SIZE,
        "root-effort indices distinguish a move from all four promotion types");
  check(detail::root_effort_index(Move(48, 56, PROMO_CAP_Q)) == detail::root_effort_index(promo_q),
        "quiet and capture promotions to the same piece share one root decision index");
  // Correction-source modes update only the selected source. Mode 0 is the legacy all-source path.
  constexpr int expected[4][3] = {{1, 2, 1}, {1, 0, 0}, {0, 2, 0}, {0, 0, 1}};
  for (int mode = 0; mode < 4; ++mode) {
    int pawn = 0, nonpawn = 0, cont = 0, score = 0;
    bool cleared = false;
    const bool ok = SearchTestAccess::correction_sources(mode, pawn, nonpawn, cont, cleared, score);
    check(ok && pawn == expected[mode][0] && nonpawn == expected[mode][1] && cont == expected[mode][2] && score > 0,
          "CorrHistMode " + std::to_string(mode) + " updates and reads only its expected source tables");
    check(cleared, "Search::clear resets correction data for CorrHistMode " + std::to_string(mode));
  }
  // Exercise the real private score_moves path for all six option combinations on Qxe5? Rxe5.
  // The target capture loses a queen to the rook on e8; history is supplied as its bounded table value.
  constexpr int target_mvv = PIECE_VALUE[PAWN] * 16 - PIECE_VALUE[QUEEN] / 16;
  for (int bad_order = 0; bad_order <= 2; ++bad_order) {
    for (int use_history = 0; use_history <= 1; ++use_history) {
      int base = 0, plus = 0, minus = 0;
      bool losing_base = false, losing_plus = false, losing_minus = false;
      const bool ok_base = SearchTestAccess::capture_score(bad_order, use_history, 0, base, losing_base);
      const bool ok_plus = SearchTestAccess::capture_score(bad_order, use_history, 16384, plus, losing_plus);
      const bool ok_minus = SearchTestAccess::capture_score(bad_order, use_history, -16384, minus, losing_minus);
      check(ok_base && ok_plus && ok_minus && losing_base && losing_plus && losing_minus,
            "score_moves sees a negative-SEE capture for all CaptHist/BadCaptOrder combinations");
      const int stage = bad_order == 1 ? (1 << 21) : bad_order == 2 ? -(1 << 20) : (1 << 24);
      check(base == stage + target_mvv, "score_moves keeps the intended bad-capture stage and MVV-LVA");
      if (use_history) {
        check(plus - base == 2048 && minus - base == -2048,
              "score_moves preserves positive and negative Capture History inside the stage");
      } else {
        check(plus == base && minus == base,
              "score_moves ignores Capture History when CaptHist is disabled");
      }
    }
  }
  int default_score = 0;
  bool default_losing = false;
  check(SearchTestAccess::capture_score(0, 0, 0, default_score, default_losing) &&
            default_losing && default_score == (1 << 24) + target_mvv,
        "default-off score_moves equals legacy MVV-LVA and its SEE classifies the capture as losing");
  // 3x2 option matrix: capture history adjusts scores without undoing BadCaptureOrder stages.
  constexpr int mvv = 12000;
  constexpr int hist_values[] = {-2048, 0, 2048};  // +/- HISTORY_MAX / 8
  for (int bad_order = 0; bad_order <= 2; ++bad_order) {
    for (bool losing_see : {false, true}) {
      for (int hist : hist_values) {
        const int score = detail::capture_order_score(mvv, hist, losing_see, bad_order);
        const int stage = losing_see && bad_order == 1 ? (1 << 21)
                        : losing_see && bad_order == 2 ? -(1 << 20)
                        : (1 << 24);
        check(score == stage + mvv + hist,
              "capture ordering option matrix preserves MVV-LVA and history (bad order " +
                  std::to_string(bad_order) + ", losing " + std::to_string(losing_see) +
                  ", history " + std::to_string(hist) + ")");
      }
    }
  }
  check(detail::capture_order_score(mvv, 0, false, 0) == (1 << 24) + mvv,
        "default-off capture ordering equals prior MVV-LVA score");
  check(detail::capture_order_score(mvv, 0, true, 1) < (1 << 22) &&
            detail::capture_order_score(mvv, 0, true, 1) > 16384,
        "BadCaptOrder=1 remains between killers and quiet-history moves");
  check(detail::capture_order_score(mvv, 2048, true, 1) < (1 << 22) &&
            detail::capture_order_score(mvv, -2048, true, 1) > 16384,
        "Capture History cannot cross BadCaptOrder=1 category boundaries");
  check(detail::capture_order_score(mvv, 2048, true, 2) < -16384 &&
            detail::capture_order_score(mvv, -2048, true, 2) < -16384,
        "BadCaptOrder=2 stays below quiet-history moves with bounded Capture History");
  // --- hashing ---
  for (const char* f : {Position::START_FEN, "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
                        "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
                        "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1"}) {
    Position p;
    p.set_fen(f);
    check(keys_consistent(p, 3), std::string("incremental zobrist == recomputed, depth 3: ") + f);
  }
  {
    Position a, b;
    Undo u;
    for (const char* s : {"g1f3", "g8f6", "b1c3"}) { Move m = parse_uci_move(a, s); a.make(m, u); }
    for (const char* s : {"b1c3", "g8f6", "g1f3"}) { Move m = parse_uci_move(b, s); b.make(m, u); }
    check(a.key() == b.key(), "transposition gives identical key");
    Position c, d;
    c.set_fen("rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2");  // ep square unusable
    d.set_fen("rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2");
    check(c.key() == d.key(), "unusable ep square does not change key");
    Position n;
    n.set_fen("rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3");  // usable ep square
    std::string before = n.fen();
    U64 k0 = n.key();
    Undo nu;
    n.make_null(nu);
    bool ok = n.key() == n.compute_key() && n.side == BLACK && n.ep == NO_SQ && n.key() != k0;
    n.unmake_null(nu);
    check(ok && n.fen() == before && n.key() == k0, "null move: key consistent, ep cleared, exact undo");
  }

  // --- transposition table ---
  {
    TranspositionTable tt(1);
    check(tt.entries() == 65536, "1 MB table has 65536 16-byte entries (" + std::to_string(tt.entries()) + ")");
    Move m(12, 28, DOUBLE_PUSH);
    constexpr U64 key = 0x1234567890ABCDEFULL;
    tt.store(key, 70, m, 42, 7, BOUND_EXACT);
    TTEntry e;
    check(tt.probe(key, 70, e) && e.tt_move() == m && e.score == 42 && e.depth == 7 && e.bound == BOUND_EXACT,
          "TT store/probe round trip");
    check(!tt.probe(key, 71, e) && tt.probe(key, 3, e) == false && tt.probe(key, 70, e), "TT rejects a different halfmove context (clock buckets: below 64 shared, from 64 exact)");
    check(!tt.probe(key ^ (1ULL << 40), 17, e), "TT rejects a different key in the same slot");
    tt.store(key, 70, Move(), 10, 2, BOUND_UPPER);  // shallow, non-exact: keeps deeper entry
    check(tt.probe(key, 70, e) && e.depth == 7 && e.tt_move() == m, "TT keeps deeper entry of same search");
    tt.new_search();
    tt.store(key, 70, Move(), 10, 2, BOUND_UPPER);  // older generation: replaced, move kept
    check(tt.probe(key, 70, e) && e.depth == 2 && e.tt_move() == m, "TT replaces old-generation entry, keeps move");
    tt.store(key, 99, Move(1, 2, QUIET), 22, 8, BOUND_EXACT);
    check(tt.probe(key, 99, e) && e.score == 22 && !tt.probe(key, 70, e),
          "same Zobrist key with another rule-50 clock replaces the mismatched context");
    tt.clear();
    check(!tt.probe(key, 99, e), "TT clear");
    int mate_in_3_at_ply_4 = VALUE_MATE - 9;  // mate delivered at ply 9 from the root
    check(score_from_tt(score_to_tt(mate_in_3_at_ply_4, 4), 4) == mate_in_3_at_ply_4 &&
              score_to_tt(mate_in_3_at_ply_4, 4) == VALUE_MATE - 5 &&
              score_from_tt(score_to_tt(-mate_in_3_at_ply_4, 4), 6) == -(VALUE_MATE - 11),
          "TT mate scores are stored relative to the node");
    TranspositionTable big(64);
    check(big.entries() == 64 * 65536, "64 MB table size");
  }
  {
    // Fine #70 (Lasker-Reichhelm): only solvable in practice with transpositions; Kb1 wins.
    Position p;
    p.set_fen("8/k7/3p4/p2P1p2/P2P1P2/8/8/K7 w - - 0 1");
    Search s;
    Limits lim;
    lim.nodes = 4000000;
    auto r = s.run(p, {}, lim);
    check(r.best.str() == "a1b1", "Fine #70 solved within 4M nodes: " + r.best.str() + " depth " + std::to_string(r.depth));
  }

  // --- null-move zugzwang protection ---
  {
    // Black is in zugzwang (only Qa2-a1-a2 is legal) but still has pieces; a plain null move
    // "passes" and hides the mate. Stockfish 16 confirms mate in 16 (60 s search).
    Position p;
    p.set_fen("8/8/8/2p5/1pp5/brpp4/qpprpK1P/1nkbn3 w - - 0 1");
    Search s;
    Limits lim;
    lim.nodes = 3000000;
    auto r = s.run(p, {}, lim);
    check(r.best.str() == "f2e1" && format_score(r.score) == "mate 16",
          "zugzwang: mate in 16 found despite null-move pruning: " + r.best.str() + " " + format_score(r.score));
    // Classic null-move test position (Rf1! wins by zugzwang); Stockfish 16: e1f1, +1.6
    p.set_fen("8/8/p1p5/1p5p/1P5p/8/PPP2K1p/4R1rk w - - 0 1");
    Search s2;
    r = s2.run(p, {}, lim);
    check(r.best.str() == "e1f1", "zugzwang: Rf1 found: " + r.best.str());
    // Pawn ending: null moves are disabled entirely (king + pawns only)
    p.set_fen("8/k7/3p4/p2P1p2/P2P1P2/8/8/K7 w - - 0 1");
    Search s3;
    lim.nodes = 4000000;
    r = s3.run(p, {}, lim);
    check(r.best.str() == "a1b1", "pawn ending with null-move pruning active elsewhere: Kb1");
  }
  {
    Position pinned, expired, capturable;
    check(pinned.set_fen("k3r3/8/8/3pP3/8/8/8/4K3 w - d6 0 2") &&
          expired.set_fen("k3r3/8/8/3pP3/8/8/8/4K3 w - - 0 2") &&
          pinned.key() == expired.key(), "pinned en passant does not change repetition key");
    check(pinned.set_fen("k7/8/8/r4pPK/8/8/8/8 w - f6 0 2") &&
          expired.set_fen("k7/8/8/r4pPK/8/8/8/8 w - - 0 2") &&
          pinned.key() == expired.key(), "en passant exposing a horizontal check does not change key");
    check(capturable.set_fen("k3r3/8/8/2PpP3/8/8/8/4K3 w - d6 0 2") &&
          expired.set_fen("k3r3/8/8/2PpP3/8/8/8/4K3 w - - 0 2") &&
          capturable.key() != expired.key() && keys_consistent(capturable, 2),
          "one legal en passant capture changes the repetition key and preserves incremental keys");
    check(capturable.set_fen("4k3/8/8/8/2pPp3/8/8/K3R3 b - d3 0 2") &&
          expired.set_fen("4k3/8/8/8/2pPp3/8/8/K3R3 b - - 0 2") &&
          capturable.key() != expired.key() && keys_consistent(capturable, 2),
          "Black's legal en passant capture changes the repetition key");
  }

  // --- evaluation ---
  {
    Position p;
    check(evaluate(p) >= 0 && evaluate(p) <= 50, "start position eval is small: " + std::to_string(evaluate(p)));
    Position m1, m2;  // same placement, different side to move
    m1.set_fen("4k3/8/8/8/8/8/8/3QK3 w - - 0 1");
    m2.set_fen("4k3/8/8/8/8/8/8/3QK3 b - - 0 1");
    check(evaluate(m1) > 0 && evaluate(m1) == -evaluate(m2), "eval is from the side to move's view");
    Position w, b;
    w.set_fen("4k3/8/8/8/8/8/8/3QK3 w - - 0 1");
    b.set_fen("3qk3/8/8/8/8/8/8/4K3 b - - 0 1");  // colour-mirrored, Black to move
    check(evaluate(w) == evaluate(b), "eval is colour-symmetric (" + std::to_string(evaluate(w)) + " vs " + std::to_string(evaluate(b)) + ")");
    check(evaluate(w) > 800, "extra queen is worth > 800 cp");
  }

  // --- tactics and mates ---
  {
    auto r = search_fen("6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1", 3);
    check(r.best.str() == "d1d8" && format_score(r.score) == "mate 1", "mate in 1: " + r.best.str() + " " + format_score(r.score));
    r = search_fen("r2qkb1r/pp2nppp/3p4/2pNN1B1/2BnP3/3P4/PPP2PPP/R2bK2R w KQkq - 1 1", 4);
    check(r.best.str() == "d5f6" && format_score(r.score) == "mate 2", "mate in 2: " + r.best.str() + " " + format_score(r.score));
    r = search_fen("r5rk/5p1p/5R2/4B3/8/8/7P/7K w - - 0 1", 6);
    check(r.best.str() == "f6a6" && format_score(r.score) == "mate 3", "mate in 3: " + r.best.str() + " " + format_score(r.score));
    r = search_fen("6k1/5ppp/8/8/8/8/3r1PPP/6K1 b - - 0 1", 3);
    check(r.best.str() == "d2d1" && format_score(r.score) == "mate 1", "black mates in 1: " + r.best.str());
    r = search_fen("6k1/5ppp/8/8/8/8/5PPP/3r2K1 w - - 0 1", 3);
    check(r.best == Move() , "checkmated root: no move");
    r = search_fen("rnb1kbnr/pppp1ppp/8/4p3/4P2q/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3", 4);
    check(r.best.str() == "f3h4" && r.score > 500, "wins hanging queen: " + r.best.str() + " " + format_score(r.score));
    // Deeper search of the same position exercises aspiration re-searches (score far
    // outside the initial window after the material win becomes visible).
    r = search_fen("rnb1kbnr/pppp1ppp/8/4p3/4P2q/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3", 8);
    check(r.best.str() == "f3h4" && r.score > 500 && r.depth == 8, "depth-8 search (aspiration) keeps f3h4: " + format_score(r.score));
    r = search_fen("r5rk/5p1p/5R2/4B3/8/8/7P/7K w - - 0 1", 9);
    check(r.best.str() == "f6a6" && format_score(r.score) == "mate 3", "mate in 3 stable at depth 9: " + format_score(r.score));
    r = search_fen("7k/8/6K1/8/8/8/8/5Q2 w - - 0 1", 3);
    check(r.best.str() == "f1f8", "prefers mate over stalemate: " + r.best.str());
    r = search_fen("6k1/8/6K1/8/8/8/8/8 w - - 0 1", 2);
    check(r.score == 0, "insufficient material (K vs K) scores 0");
    r = search_fen("6k1/8/6K1/8/8/8/8/1N6 w - - 0 1", 4);
    check(r.score == 0, "K+N vs K scores 0");
  }

  // --- stalemate, 50-move rule, repetition ---
  {
    auto r = search_fen("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1", 3);
    check(r.best == Move() && r.score == 0, "stalemated root: no move, score 0");
    r = search_fen("7k/8/8/8/8/8/8/K5Q1 w - - 99 80", 4);
    check(r.score == 0, "50-move rule: quiet moves at halfmove 99 draw (score " + format_score(r.score) + ")");
    r = search_fen("7k/8/8/8/8/8/8/K5Q1 w - - 0 80", 4);
    check(r.score > 800, "same position without 50-move pressure is winning (" + format_score(r.score) + ")");
    // Draw rules must also hold at the search horizon (quiescence search).
    r = search_fen("7k/8/8/8/8/8/8/K5Q1 w - - 99 80", 1);
    check(r.score == 0, "50-move rule at the horizon (depth 1): score " + format_score(r.score));
    r = search_fen("6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 99 80", 1);
    check(r.best.str() == "d1d8" && format_score(r.score) == "mate 1", "mate beats 50-move rule at the horizon: " + format_score(r.score));
    // White (a queen down) escapes by threefold repetition: S0 occurred twice before.
    const char* S0 = "6k1/8/8/7q/8/8/8/1K6 b - - 6 50";
    r = search_fen(S0, 5, {"g8h8", "b1a1", "h8g8", "a1b1", "g8h8", "b1a1", "h8g8"});
    check(r.best.str() == "a1b1" && r.score == 0, "claims threefold repetition: " + r.best.str() + " " + format_score(r.score));
    // With only one earlier occurrence, returning is just a twofold repetition: no draw.
    r = search_fen(S0, 5, {"g8h8", "b1a1", "h8g8"});
    check(r.score < -500, "twofold repetition with game history is not a draw (" + format_score(r.score) + ")");
  }
  {
    // Same piece placement is not the same search state when the rule-50 clock
    // differs. Exercise all requested boundaries, bounds, and both search paths.
    const int clocks[] = {0, 90, 95, 96, 97, 99, 100};
    const Bound bounds[] = {BOUND_EXACT, BOUND_LOWER, BOUND_UPPER};
    const char* bound_names[] = {"EXACT", "LOWER", "UPPER"};
    for (int clock : clocks) {
      Position root;
      const int root_clock = clock == 0 ? 0 : clock - 1;
      const std::string fen = "7k/6p1/8/8/8/8/PP6/K7 w - - " + std::to_string(root_clock) + " 1";
      bool valid = root.set_fen(fen);
      Move safe = parse_uci_move(root, "a2a3");
      Move target = parse_uci_move(root, clock == 0 ? "b2b3" : "a1b1");
      Position child = root;
      Undo u;
      child.make(target, u);
      check(valid && child.halfmove == clock, "rule-50 test reaches halfmove " + std::to_string(clock));

      for (bool main_search : {false, true}) for (int bi = 0; bi < 3; ++bi) {
        Limits lim;
        lim.depth = main_search ? 3 : 1;
        lim.searchmoves = {safe, target};
        Search clean(64);
        clean.tt.store(root.key(), std::uint8_t(root_clock), safe, 0, 0, BOUND_UPPER);
        auto expected = clean.run(root, {}, lim);

        Search tagged(64);
        tagged.tt.store(root.key(), std::uint8_t(root_clock), safe, 0, 0, BOUND_UPPER);
        const std::uint8_t wrong_clock = std::uint8_t(clock == 0 ? 70 : 0);
        const int score = bounds[bi] == BOUND_LOWER ? 5000 : -5000;
        tagged.tt.store(child.key(), wrong_clock, Move(), score, 10, bounds[bi]);
        auto actual = tagged.run(root, {}, lim);
        check(actual.best == expected.best && actual.score == expected.score && actual.nodes == expected.nodes,
              std::string(main_search ? "main" : "qsearch") + " rejects wrong-clock " + bound_names[bi] +
                  " at halfmove " + std::to_string(clock));
      }
    }

    // Irreversible moves reset the clock, so their resulting TT context is again zero.
    Position p;
    check(p.set_fen("7k/6p1/8/8/8/8/PP6/K7 w - - 99 1"), "rule-50 reset FEN");
    Undo u;
    p.make(parse_uci_move(p, "a2a3"), u);
    check(p.halfmove == 0, "pawn move resets halfmove clock");
    Position capture;
    check(capture.set_fen("7k/7p/8/8/8/8/8/K6R w - - 99 1"), "capture reset FEN");
    Move take = parse_uci_move(capture, "h1h7");
    if (!(take == Move())) {
      capture.make(take, u);
      check(capture.halfmove == 0, "capture resets halfmove clock");
    } else check(false, "capture reset move is legal");
  }

  // --- limits and control ---
  {
    Position p;
    Search s;
    Limits lim;
    lim.nodes = 5000;
    auto r = s.run(p, {}, lim);
    check(r.nodes <= 5000 + 1 && !(r.best == Move()), "node limit respected (" + std::to_string(r.nodes) + ")");
    Search s2;
    Limits l2;
    l2.movetime = 200;
    auto t0 = std::chrono::steady_clock::now();
    r = s2.run(p, {}, l2);
    auto ms = std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - t0).count();
    check(ms >= 160 && ms <= 250 && !(r.best == Move()), "movetime 200 (minus 30 ms overhead) used and respected (" + std::to_string(ms) + " ms)");
    // Deliberately slow synchronous info consumer: once the deadline is past,
    // a second iteration must not be started even if fewer than 1024 nodes ran.
    Search clock_s;
    Limits clock_l;
    clock_l.movetime = 100;
    clock_l.move_overhead = 0;
    int reports = 0;
    auto clock_r = clock_s.run(p, {}, clock_l, [&](const std::string&) {
      if (++reports == 1) std::this_thread::sleep_for(std::chrono::milliseconds(120));
    });
    check(reports == 1 && clock_r.depth == 1 && !(clock_r.best == Move()),
          "expired clock after info: keep completed depth-1 move");
    // A pre-aborted timed search models a deadline consumed before depth one.
    // A legal cached move is preferable to the arbitrary first generated move.
    auto emergency = std::make_unique<Search>();
    Limits tiny; tiny.movetime = 1; tiny.move_overhead = 0;
    Move known = parse_uci_move(p, "e2e4");
    emergency->tt.store(p.key(), std::uint8_t(p.halfmove), known, 0, 3, BOUND_EXACT);
    emergency->stop = true;
    auto er = emergency->run(p, {}, tiny);
    check(er.depth == 0 && er.best == known, "deadline fallback uses legal cached move");
    tiny.searchmoves = {parse_uci_move(p, "h2h3")};
    er = emergency->run(p, {}, tiny);
    check(er.best.str() == "h2h3", "deadline fallback respects restricted root");
    tiny.searchmoves.clear();
    emergency->tt.store(p.key(), std::uint8_t(p.halfmove), Move(0, 63, QUIET), 0, 3, BOUND_EXACT);
    er = emergency->run(p, {}, tiny);
    check(!(parse_uci_move(p, er.best.str()) == Move()), "deadline fallback ignores illegal cached move");
    Search s3;
    Limits l3;
    l3.infinite = true;
    std::thread stopper([&] { std::this_thread::sleep_for(std::chrono::milliseconds(150)); s3.stop = true; });
    t0 = std::chrono::steady_clock::now();
    r = s3.run(p, {}, l3);
    stopper.join();
    ms = std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - t0).count();
    check(ms >= 140 && ms <= 300 && !(r.best == Move()), "external stop ends infinite search (" + std::to_string(ms) + " ms)");
    Search s4;
    Limits l4;
    l4.time[WHITE] = 2000; l4.time[BLACK] = 2000;
    t0 = std::chrono::steady_clock::now();
    r = s4.run(p, {}, l4);
    ms = std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - t0).count();
    check(ms < 700, "clock 2s: uses a fraction of remaining time (" + std::to_string(ms) + " ms)");
    Search s5;
    Limits l5;
    l5.depth = 4;
    l5.searchmoves = {parse_uci_move(p, "a2a3")};
    r = s5.run(p, {}, l5);
    check(r.best.str() == "a2a3", "searchmoves restricts root moves");
    // PV nodes take no hash cutoffs, so the reported PV reaches the nominal depth
    Search s6;
    Limits l6;
    l6.depth = 7;
    r = s6.run(p, {}, l6);
    bool legal_pv = true;
    Position q = p;
    for (Move m : r.pv) {
      if (parse_uci_move(q, m.str()) == Move()) { legal_pv = false; break; }
      Undo u;
      q.make(m, u);
    }
    check(int(r.pv.size()) >= 7 && legal_pv, "PV is legal and full length at depth 7 (" + std::to_string(r.pv.size()) + " moves)");
    // determinism: same fixed-depth search twice gives identical node counts
    Search a, b;
    Limits ld;
    ld.depth = 5;
    check(a.run(p, {}, ld).nodes == b.run(p, {}, ld).nodes, "fixed-depth search is deterministic");
  }

  std::printf(fails ? "%d FAILED\n" : "all passed\n", fails);
  return fails ? 1 : 0;
}
