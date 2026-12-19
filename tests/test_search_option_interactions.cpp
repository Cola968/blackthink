#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <string>
#include "search.hpp"
#include "see.hpp"

namespace bt {
struct SearchTestAccess {
  static int score_move(Search& search, const Position& position, Move move) {
    search.pos_ = position;
    MoveList list;
    list.add(move);
    int scores[1] = {};
    search.score_moves(list, scores, 0, Move());
    return scores[0];
  }

  static void set_capture_history(Search& search, const Position& position, Move move, int value) {
    const int victim = move.flags() == EP_CAPTURE ? PAWN : type_of(position.piece_on(move.to()));
    search.capt_hist_[position.piece_on(move.from())][move.to()][victim] = std::int16_t(value);
  }

  static bool correction_update_allowed(const Search& search, bool has_excl) {
    return Search::correction_update_allowed(has_excl, search.params.corr_excl);
  }

  static std::size_t root_move_index(Move move) { return Search::root_move_index(move); }
  static std::size_t root_move_slots() { return Search::ROOT_MOVE_SLOTS; }
};
}  // namespace bt

static int failures = 0;
static void check(bool ok, const char* label) {
  std::printf("%s %s\n", ok ? "ok  " : "FAIL", label);
  if (!ok) ++failures;
}

int main() {
  using namespace bt;

  // DiagNoLMR is a diagnostic invariant, not an integer-LMR-only option.
  // With the diagnostic enabled, fractional and integer table modes must search
  // the same tree. A live fractional control proves this position reaches LMR.
  Position start;
  Search integer_diag, fractional_diag, fractional_live;
  integer_diag.params.diag_no_lmr = 1;
  fractional_diag.params.diag_no_lmr = 1;
  fractional_diag.params.lmr_frac = 1;
  fractional_live.params.lmr_frac = 1;
  integer_diag.apply_params();
  fractional_diag.apply_params();
  fractional_live.apply_params();
  Limits lmr_limits;
  lmr_limits.depth = 7;
  const auto integer_result = integer_diag.run(start, {}, lmr_limits);
  const auto fractional_result = fractional_diag.run(start, {}, lmr_limits);
  const auto live_result = fractional_live.run(start, {}, lmr_limits);
  check(integer_result.best == fractional_result.best &&
            integer_result.score == fractional_result.score &&
            integer_result.nodes == fractional_result.nodes &&
            integer_result.pv == fractional_result.pv,
        "DiagNoLMR produces identical search with integer and fractional LMR tables");
  check(live_result.nodes != integer_result.nodes,
        "fractional LMR control changes node count, proving the test reaches the reduction path");

  // A queen captures a pawn that is defended by the c6 pawn: this is a negative-SEE capture.
  Position position;
  const bool fen_ok = position.set_fen("4k3/8/2p5/3p4/3Q4/8/8/4K3 w - - 0 1");
  const Move losing_capture = parse_uci_move(position, "d4d5");
  check(fen_ok && losing_capture != Move() && !see_ge(position, losing_capture, 0),
        "capture-history case is a legal negative-SEE capture");

  // Cover CaptHist off/on crossed with BadCaptOrder 0/1/2. When enabled, history
  // remains a secondary score inside the selected capture category, in either direction.
  for (int bad_order = 0; bad_order <= 2; ++bad_order) {
    Search no_history;
    no_history.params.bad_capt_order = bad_order;
    no_history.params.capt_hist = 0;
    SearchTestAccess::set_capture_history(no_history, position, losing_capture, 12000);
    const int off_score = SearchTestAccess::score_move(no_history, position, losing_capture);

    Search positive_history;
    positive_history.params.bad_capt_order = bad_order;
    positive_history.params.capt_hist = 1;
    SearchTestAccess::set_capture_history(positive_history, position, losing_capture, 12000);
    const int positive_score = SearchTestAccess::score_move(positive_history, position, losing_capture);

    Search negative_history;
    negative_history.params.bad_capt_order = bad_order;
    negative_history.params.capt_hist = 1;
    SearchTestAccess::set_capture_history(negative_history, position, losing_capture, -12000);
    const int negative_score = SearchTestAccess::score_move(negative_history, position, losing_capture);

    check(positive_score - off_score == 1500 && off_score - negative_score == 1500,
          bad_order == 0 ? "CaptHist survives normal capture ordering"
                         : bad_order == 1 ? "CaptHist survives BadCaptOrder=1 category assignment"
                                          : "CaptHist survives BadCaptOrder=2 category assignment");
    if (bad_order == 0) {
      check(negative_score > (1 << 24), "normal capture remains in the good-capture score band");
    } else if (bad_order == 1) {
      check(negative_score > (1 << 18) && positive_score < (1 << 22),
            "BadCaptOrder=1 capture remains below killers and above quiets");
    } else {
      check(positive_score < 0, "BadCaptOrder=2 capture remains below quiet-move categories");
    }
  }

  // Root node-effort tracking must distinguish promotion choices with the same from/to.
  const Move promotions[] = {
      Move(48, 56, PROMO_N), Move(48, 56, PROMO_B),
      Move(48, 56, PROMO_R), Move(48, 56, PROMO_Q)};
  bool promotions_distinct = true;
  for (int i = 0; i < 4; ++i) {
    const auto index = SearchTestAccess::root_move_index(promotions[i]);
    promotions_distinct &= index < SearchTestAccess::root_move_slots();
    for (int j = 0; j < i; ++j)
      promotions_distinct &= index != SearchTestAccess::root_move_index(promotions[j]);
  }
  promotions_distinct &= SearchTestAccess::root_move_index(Move(48, 56, QUIET)) !=
                         SearchTestAccess::root_move_index(promotions[0]);
  check(promotions_distinct, "root-effort key separates all four promotions and the non-promotion move");

  // CorrExcl must control only excluded-search learning while preserving the old
  // default behavior (singular-exclusion updates are suppressed unless explicitly allowed).
  Search default_corr_exclusion;
  check(default_corr_exclusion.params.corr_excl == 1 &&
            !SearchTestAccess::correction_update_allowed(default_corr_exclusion, true) &&
            SearchTestAccess::correction_update_allowed(default_corr_exclusion, false),
        "CorrExcl default preserves exclusion of singular-search updates");
  default_corr_exclusion.params.corr_excl = 0;
  check(SearchTestAccess::correction_update_allowed(default_corr_exclusion, true),
        "CorrExcl=0 explicitly allows excluded-search correction updates");

  // Optional correction telemetry must report activity without changing a deterministic search.
  Position corr_position;
  Search corr_plain, corr_diagnostic;
  corr_plain.params.corr_hist = 1;
  corr_diagnostic.params.corr_hist = 1;
  corr_diagnostic.params.corr_hist_diag = 1;
  Limits corr_limits;
  corr_limits.depth = 5;
  std::string corr_line;
  const auto corr_plain_result = corr_plain.run(corr_position, {}, corr_limits);
  const auto corr_diag_result = corr_diagnostic.run(corr_position, {}, corr_limits, [&](const std::string& line) {
    if (line.find("info string corrhistdiag ") == 0) corr_line = line;
  });
  check(corr_plain_result.best == corr_diag_result.best &&
            corr_plain_result.score == corr_diag_result.score &&
            corr_plain_result.nodes == corr_diag_result.nodes &&
            corr_plain_result.pv == corr_diag_result.pv,
        "Correction History telemetry leaves search result and node count unchanged");
  check(!corr_line.empty() && corr_line.find("evals=0") == std::string::npos,
        "Correction History telemetry emits non-empty evaluation counters");

  // With both options off, stored history must not affect the release default.
  Search default_a, default_b;
  SearchTestAccess::set_capture_history(default_b, position, losing_capture, 12000);
  const int score_a = SearchTestAccess::score_move(default_a, position, losing_capture);
  const int score_b = SearchTestAccess::score_move(default_b, position, losing_capture);
  check(score_a == score_b, "default CaptHist=0 and BadCaptOrder=0 ordering is unchanged");

  std::printf(failures ? "%d FAILED\n" : "all passed\n", failures);
  return failures ? 1 : 0;
}
