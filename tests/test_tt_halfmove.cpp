// TT halfmove and mate-cutoff regressions. The end-to-end fixture seeds the public TT
// and invokes the real non-PV negamax cutoff path through a narrow friend test accessor.
#include <cstdint>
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
  static int seeded_mate_search(int current_clock, int stored_clock, int stored_score, int alpha, int beta) {
    Search s(1);
    Position p;
    const std::string fen =
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - " +
        std::to_string(current_clock) + " 1";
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
               stored_score, 8, BOUND_EXACT);
    return s.negamax(1, alpha, beta, 1, 0);
  }
};
}  // namespace bt

int main() {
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

  int score = SearchTestAccess::seeded_mate_search(63, 0, long_positive, pos_alpha, pos_beta);
  CHECK(score > -VALUE_MATE_BOUND && score < VALUE_MATE_BOUND,
        "0->63 positive long-mate TT entry does not cut off negamax");
  score = SearchTestAccess::seeded_mate_search(63, 0, long_negative, neg_alpha, neg_beta);
  CHECK(score > -VALUE_MATE_BOUND && score < VALUE_MATE_BOUND,
        "0->63 negative long-mate TT entry does not cut off negamax");

  score = SearchTestAccess::seeded_mate_search(62, 0, long_positive, pos_alpha, pos_beta);
  CHECK(score == score_from_tt(long_positive, 1), "long positive mate remains reusable at clock 62");
  score = SearchTestAccess::seeded_mate_search(62, 0, long_negative, neg_alpha, neg_beta);
  CHECK(score == score_from_tt(long_negative, 1), "long negative mate remains reusable at clock 62");

  score = SearchTestAccess::seeded_mate_search(0, 63, long_positive, pos_alpha, pos_beta);
  CHECK(score == score_from_tt(long_positive, 1), "63->0 positive mate is reusable with more Rule-50 headroom");
  score = SearchTestAccess::seeded_mate_search(0, 63, long_negative, neg_alpha, neg_beta);
  CHECK(score == score_from_tt(long_negative, 1), "63->0 negative mate is reusable with more Rule-50 headroom");

  const int five_from_node_positive = score_to_tt(VALUE_MATE - 8, 3);  // five plies from this node
  const int five_from_node_negative = score_to_tt(-VALUE_MATE + 8, 3);
  score = SearchTestAccess::seeded_mate_search(94, 94, five_from_node_positive, pos_alpha, pos_beta);
  CHECK(score == score_from_tt(five_from_node_positive, 1), "five-ply mate is reusable at clock 94 (99)");
  score = SearchTestAccess::seeded_mate_search(95, 95, five_from_node_positive, pos_alpha, pos_beta);
  CHECK(score > -VALUE_MATE_BOUND && score < VALUE_MATE_BOUND, "positive mate reaching clock 100 is re-searched");
  score = SearchTestAccess::seeded_mate_search(95, 95, five_from_node_negative, neg_alpha, neg_beta);
  CHECK(score > -VALUE_MATE_BOUND && score < VALUE_MATE_BOUND, "negative mate reaching clock 100 is re-searched");

  std::printf(fails ? "FAILED %d\n" : "ALL PASSED\n", fails);
  return fails != 0;
}
