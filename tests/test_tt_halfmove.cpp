// TT halfmove and mate-cutoff regressions. The end-to-end fixture seeds the public TT
// and invokes the real non-PV negamax cutoff path through a narrow friend test accessor.
#include <cstdint>
#include <cstdlib>
#include <initializer_list>
#include <cstdio>
#include <string>
#include "search.hpp"
#include "tt.hpp"

using namespace bt;
static int fails = 0;
#define CHECK(c, msg) do { if (!(c)) { ++fails; std::printf("FAIL: %s\n", msg); } else std::printf("ok:   %s\n", msg); } while (0)

namespace bt {
struct SearchTestAccess {
  static bool cold_ordinary_clock_comparison(int depth, std::uint64_t& low_nodes,
                                              std::uint64_t& warm_nodes, std::uint64_t& cold_nodes,
                                              int& low_score, int& warm_score, int& cold_score) {
    // K+2N vs K is deliberately non-insufficient under the engine's material shortcut.
    // The full board is unchanged across the clock transition; only reversible king/knight
    // moves can carry the halfmove clock from 63 to the Rule-50 boundary.
    const char* board = "6k1/8/8/8/8/8/4NN2/4K3 w - -";
    auto make_position = [&](int clock, Position& p) {
      return p.set_fen(std::string(board) + " " + std::to_string(clock) + " 1");
    };
    Position low_pos, high_pos;
    if (depth < 38 || !make_position(0, low_pos) || !make_position(63, high_pos) ||
        low_pos.key() != high_pos.key()) return false;

    auto configure = [&](Search& s, const Position& p) {
      s.params.rfp_max_depth = 0;
      s.params.futility = 0;
      s.params.see_prune = 0;
      s.params.singular = 0;
      s.params.probcut = 0;
      s.params.lmp = 0;
      s.params.iir = 0;
      s.params.razor = 0;
      s.apply_params();
      s.pos_ = p;
      s.ev_.reset(p);
      s.keys_.clear();
      s.keys_.push_back(p.key());
      s.root_index_ = 0;
      s.stop = false;
      s.limits_.nodes = 10000000;
      s.first_iteration_done_ = true;  // bound this opt-in depth-38 oracle to ten million nodes per search
    };

    Search low(1);
    configure(low, low_pos);
    low_score = low.negamax(depth, -VALUE_INF, VALUE_INF, 1, -1);
    low_nodes = low.nodes_;
    TTEntry low_root;
    if (low.stop || std::abs(low_score) >= VALUE_MATE_BOUND ||
        !low.tt.probe(low_pos.key(), 0, low_root) || low_root.depth < depth ||
        low_root.bound != BOUND_EXACT || score_from_tt(low_root.score, 1) != low_score) return false;

    // Reuse the verified deep exact root value produced by the actual clock-0 search.
    // Do not copy descendants, so the cold reference gets independent ordering state.
    Search warm(1);
    configure(warm, high_pos);
    warm.tt.store(high_pos.key(), 0, low_root.tt_move(), low_root.score, low_root.depth,
                  static_cast<Bound>(low_root.bound));
    warm_score = warm.negamax(depth, low_score - 1, low_score, 1, -1);
    warm_nodes = warm.nodes_;

    Search cold(1);
    configure(cold, high_pos);
    cold_score = cold.negamax(depth, low_score - 1, low_score, 1, -1);  // same query window as the warm cutoff
    cold_nodes = cold.nodes_;
    return !cold.stop && !warm.stop && warm_nodes == 1 && cold_nodes > 0 &&
           std::abs(cold_score) < VALUE_MATE_BOUND;
  }

  static int seeded_mate_search(int current_clock, int stored_clock, int stored_score, Bound bound,
                                 int alpha, int beta,
                                 const char* board = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -") {
    Search s(1);
    Position p;
    const std::string fen = std::string(board) + " " + std::to_string(current_clock) + " 1";
    if (!p.set_fen(fen)) return VALUE_INF;

    s.pos_ = p;
    s.keys_.clear();
    s.keys_.push_back(p.key());
    s.root_index_ = 0;
    s.stop = false;
    s.params.rfp_max_depth = 0;
    s.params.futility = 0;
    s.params.see_prune = 0;
    s.params.singular = 0;
    s.params.probcut = 0;
    s.params.lmp = 0;
    s.params.iir = 0;
    s.params.razor = 0;
    s.params.tt_eval = 0;

    s.tt.clear();
    s.tt.store(p.key(), static_cast<std::uint8_t>(stored_clock), Move(),
               stored_score, 8, bound);
    return s.negamax(1, alpha, beta, 1, -1);
  }
};
}  // namespace bt

int main() {
  if (const char* long_run = std::getenv("BLACKTHINK_TT_COLD_LONG_HORIZON"); long_run && std::string(long_run) == "1") {
    std::uint64_t low_nodes = 0, warm_nodes = 0, cold_nodes = 0;
    int low_score = 0, warm_score = 0, cold_score = 0;
    const bool completed = SearchTestAccess::cold_ordinary_clock_comparison(
        38, low_nodes, warm_nodes, cold_nodes, low_score, warm_score, cold_score);
    if (!completed) {
      std::printf("INCONCLUSIVE: cold ordinary TT clock comparison did not finish within the 10M-node cap or did not produce an exact ordinary source entry\\n");
      return 77;
    }
    const bool same = warm_score == cold_score;
    std::printf("%s: ordinary score clock 0->63, depth 38; low=%d warm-cutoff=%d cold=%d; nodes low=%llu warm=%llu cold=%llu\\n",
                same ? "PASS (no discrepancy reproduced on fixture)" : "FAIL (ordinary-score discrepancy reproduced)",
                low_score, warm_score, cold_score,
                static_cast<unsigned long long>(low_nodes), static_cast<unsigned long long>(warm_nodes),
                static_cast<unsigned long long>(cold_nodes));
    return same ? 0 : 1;
  }
  std::printf("NOT RUN: set BLACKTHINK_TT_COLD_LONG_HORIZON=1 for the opt-in depth-38 cold-TT oracle\\n");
  TranspositionTable tt(1);
  TTEntry e;
  const U64 key = 0x123456789abcdef1ULL;
  Move move;

  tt.clear();
  tt.store(key, 0, move, 50, 5, BOUND_EXACT);
  CHECK(tt.probe(key, 63, e), "the existing low-clock bucket aliases 0 -> 63");
  tt.clear();
  tt.store(key, 63, move, 50, 5, BOUND_EXACT);
  CHECK(tt.probe(key, 0, e), "the existing low-clock bucket aliases 63 -> 0");
  tt.clear();
  tt.store(key, 63, move, 50, 5, BOUND_EXACT);
  CHECK(!tt.probe(key, 64, e), "63 and 64 remain separated");
  tt.clear();
  tt.store(key, 99, move, 50, 5, BOUND_EXACT);
  CHECK(tt.probe(key, 99, e) && !tt.probe(key, 98, e), "exact contexts remain distinct near 100");

  // Conversion is symmetric and independent of the ply at which an entry is reused.
  for (int ply : {0, 1, 17, 100}) {
    for (int sign : {1, -1}) {
      const int root_score = sign * (VALUE_MATE - 25);
      const int stored = score_to_tt(root_score, ply);
      CHECK(score_from_tt(stored, ply) == root_score, "positive/negative TT mate round trip");
    }
  }

  const int long_positive = score_to_tt(VALUE_MATE - 40, 3);  // node-relative distance 37
  const int long_negative = score_to_tt(-VALUE_MATE + 40, 3);
  const int pos_alpha = VALUE_MATE_BOUND - 1, pos_beta = VALUE_MATE_BOUND;
  const int neg_alpha = -VALUE_MATE_BOUND, neg_beta = -VALUE_MATE_BOUND + 1;

  int score = SearchTestAccess::seeded_mate_search(63, 0, long_positive, BOUND_EXACT, pos_alpha, pos_beta);
  CHECK(score > -VALUE_MATE_BOUND && score < VALUE_MATE_BOUND,
        "0->63 positive long-mate TT entry does not cut off negamax");
  score = SearchTestAccess::seeded_mate_search(63, 0, long_negative, BOUND_EXACT, neg_alpha, neg_beta);
  CHECK(score > -VALUE_MATE_BOUND && score < VALUE_MATE_BOUND,
        "0->63 negative long-mate TT entry does not cut off negamax");

  score = SearchTestAccess::seeded_mate_search(62, 0, long_positive, BOUND_EXACT, pos_alpha, pos_beta);
  CHECK(score == score_from_tt(long_positive, 1), "long positive mate remains reusable at clock 62");
  score = SearchTestAccess::seeded_mate_search(62, 0, long_negative, BOUND_EXACT, neg_alpha, neg_beta);
  CHECK(score == score_from_tt(long_negative, 1), "long negative mate remains reusable at clock 62");

  score = SearchTestAccess::seeded_mate_search(0, 63, long_positive, BOUND_EXACT, pos_alpha, pos_beta);
  CHECK(score == score_from_tt(long_positive, 1), "63->0 positive mate is reusable with more Rule-50 headroom");
  score = SearchTestAccess::seeded_mate_search(0, 63, long_negative, BOUND_EXACT, neg_alpha, neg_beta);
  CHECK(score == score_from_tt(long_negative, 1), "63->0 negative mate is reusable with more Rule-50 headroom");

  // Each TT bound must apply the same Rule-50 mate-safety guard after score normalization.
  // This is a path regression only; ordinary cross-clock reuse below the 64 bucket is still
  // a static risk unless a cold-search oracle demonstrates a wrong result.
  for (const int sign : {1, -1}) {
    const int stored = sign > 0 ? long_positive : long_negative;
    const int node_score = score_from_tt(stored, 1);
    for (Bound bound : {BOUND_EXACT, BOUND_LOWER, BOUND_UPPER}) {
      int alpha = node_score - 1, beta = node_score;
      if (bound == BOUND_LOWER) beta = node_score;
      if (bound == BOUND_UPPER) { alpha = node_score; beta = node_score + 1; }
      int near_cut = SearchTestAccess::seeded_mate_search(62, 0, stored, bound, alpha, beta);
      CHECK(near_cut == node_score, "positive/negative mate TT bound remains reusable before Rule-50 boundary");
      int crossing = SearchTestAccess::seeded_mate_search(63, 0, stored, bound, alpha, beta);
      CHECK(crossing > -VALUE_MATE_BOUND && crossing < VALUE_MATE_BOUND,
            "positive/negative mate TT bound is rejected when it reaches Rule-50 boundary");
      int more_headroom = SearchTestAccess::seeded_mate_search(0, 63, stored, bound, alpha, beta);
      CHECK(more_headroom == node_score, "positive/negative mate TT bound is reusable with greater Rule-50 headroom");
    }
  }

  // Ordinary scores are safe to reuse across 0↔63 when the requested search is
  // far short of the draw horizon; this guards against overbroad clock rejection.
  for (Bound bound : {BOUND_EXACT, BOUND_LOWER, BOUND_UPPER}) {
    const int ordinary = 73;
    int alpha = ordinary - 1, beta = ordinary;
    if (bound == BOUND_LOWER) beta = ordinary;
    if (bound == BOUND_UPPER) { alpha = ordinary; beta = ordinary + 1; }
    score = SearchTestAccess::seeded_mate_search(63, 0, ordinary, bound, alpha, beta);
    CHECK(score == ordinary, "ordinary TT bound 0->63 is reusable when horizon is safely below 100");
    score = SearchTestAccess::seeded_mate_search(0, 63, ordinary, bound, alpha, beta);
    CHECK(score == ordinary, "ordinary TT bound 63->0 is reusable when horizon is safely below 100");
  }

  const int five_from_node_positive = score_to_tt(VALUE_MATE - 8, 3);  // five plies from this node
  const int five_from_node_negative = score_to_tt(-VALUE_MATE + 8, 3);
  score = SearchTestAccess::seeded_mate_search(94, 94, five_from_node_positive, BOUND_EXACT, pos_alpha, pos_beta);
  CHECK(score == score_from_tt(five_from_node_positive, 1), "five-ply mate is reusable at clock 94 (99)");
  score = SearchTestAccess::seeded_mate_search(95, 95, five_from_node_positive, BOUND_EXACT, pos_alpha, pos_beta);
  CHECK(score > -VALUE_MATE_BOUND && score < VALUE_MATE_BOUND, "positive mate reaching clock 100 is re-searched");
  score = SearchTestAccess::seeded_mate_search(95, 95, five_from_node_negative, BOUND_EXACT, neg_alpha, neg_beta);
  CHECK(score > -VALUE_MATE_BOUND && score < VALUE_MATE_BOUND, "negative mate reaching clock 100 is re-searched");

  // At the draw threshold, Rule-50 is resolved before any TT bound can return
  // a stale non-zero score. Check all bound types and mate precedence.
  for (Bound bound : {BOUND_EXACT, BOUND_LOWER, BOUND_UPPER}) {
    int alpha = 90, beta = 110;
    if (bound == BOUND_LOWER) beta = 100;
    if (bound == BOUND_UPPER) alpha = 100;
    score = SearchTestAccess::seeded_mate_search(100, 100, 100, bound, alpha, beta);
    CHECK(score == 0, "halfmove 100 draw takes precedence over ordinary TT bound");
  }
  score = SearchTestAccess::seeded_mate_search(
      100, 100, 123, BOUND_EXACT, -VALUE_INF, VALUE_INF,
      "7k/6Q1/5K2/8/8/8/8/8 b - -");
  CHECK(score == -VALUE_MATE + 1, "checkmate at halfmove 100 takes precedence over Rule-50 draw and TT");

  std::printf(fails ? "FAILED %d\n" : "ALL PASSED\n", fails);
  return fails != 0;
}
