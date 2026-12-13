#include <stdexcept>
#include <iostream>
#include <memory>
#include <sstream>
#define private public
#include "search.hpp"
#include "see.hpp"
#undef private

using namespace bt;

static int checks = 0;
static void check(bool result, const char* message) {
  ++checks;
  if (!result) throw std::runtime_error(message);
}
static void setup(Search& s, const char* fen) {
  s.clear();
  check(s.pos_.set_fen(fen), "invalid test FEN");
  s.apply_params();
  s.ev_.reset(s.pos_);
  s.keys_ = {s.pos_.key()};
  s.limits_.infinite = true;
  s.prepare_clock(false);
  s.start_tp_ = std::chrono::steady_clock::now();
  s.stop = false;
}
static void put(Search& s, Move m, int score, int depth, Bound bound, int ply = 1) {
  s.tt.store(s.pos_.key(), std::uint8_t(s.pos_.halfmove), m,
             score_to_tt(score, ply), depth, bound);
}
int main() {
  try {
    auto owner = std::make_unique<Search>(1);
    auto& s = *owner;
    constexpr const char* fen = "r6k/8/8/8/8/8/Q7/6K1 b - - 0 1";
    setup(s, fen);
    check(s.params.threat_tt_validate == 0 && s.params.threat_live_cutoff == 0, "experimental default");
    const Move capture = parse_uci_move(s.pos_, "a8a2");
    check(capture != Move(), "legal capture");
    auto hint = [&](Move m, int score, int depth, Bound b) {
      s.tt.clear();
      put(s, m, score, depth, b);
      return s.validated_tt_threat(3, 50, 1);
    };
    check(hint(capture, 100, 3, BOUND_LOWER) == capture, "lower cutoff");
    check(hint(capture, 50, 3, BOUND_EXACT) == capture, "exact threshold");
    check(hint(capture, 49, 3, BOUND_LOWER) == Move(), "stale window");
    check(hint(capture, 100, 3, BOUND_UPPER) == Move(), "upper bound");
    check(hint(capture, 100, 2, BOUND_LOWER) == Move(), "shallow bound");
    check(hint(Move(), 100, 3, BOUND_LOWER) == Move(), "empty move");
    check(hint(Move(56, 8, QUIET), 100, 3, BOUND_LOWER) == Move(), "wrong move flag");
    hint(capture, 100, 3, BOUND_LOWER);
    put(s, Move(), 49, 4, BOUND_LOWER);
    check(s.validated_tt_threat(3, 50, 1) == Move(), "retained move below window");
    setup(s, "r6k/8/8/p7/8/8/Q7/6K1 b - - 0 1");
    put(s, capture, 100, 3, BOUND_LOWER);
    check(s.validated_tt_threat(3, 50, 1) == Move(), "blocked rook");
    setup(s, "4k3/4r2Q/8/8/8/8/8/K3R3 b - - 0 1");
    put(s, Move(52, 55, CAPTURE), 100, 3, BOUND_LOWER);
    check(s.validated_tt_threat(3, 50, 1) == Move(), "pinned rook");
    setup(s, fen);
    Search::CutoffEvidence evidence;
    check(s.qsearch(-1, 0, 0, -1, &evidence) >= 0 &&
          evidence.source == Search::CutoffSource::SearchedMove &&
          evidence.move == capture, "qsearch live cutoff");
    setup(s, fen);
    evidence = {capture, Search::CutoffSource::SearchedMove};
    check(s.qsearch(-10001, -10000, 0, -1, &evidence) >= -10000 &&
          evidence.source == Search::CutoffSource::None &&
          evidence.move == Move(), "stand pat is not a move");
    setup(s, fen);
    put(s, capture, 100, 3, BOUND_LOWER);
    check(s.qsearch(-1, 0, 0, -1, &evidence) == 100 &&
          evidence.source == Search::CutoffSource::TranspositionTable &&
          evidence.move == Move() && evidence.tt_entry.tt_move() == capture, "TT cutoff is not live move");
    check(s.negamax(2, -1, 0, 0, -1, &evidence) == 100 &&
          evidence.source == Search::CutoffSource::TranspositionTable &&
          evidence.move == Move(), "main search TT provenance");
    setup(s, fen);
    check(s.negamax(0, -1, 0, 0, -1, &evidence) >= 0 &&
          evidence.source == Search::CutoffSource::SearchedMove &&
          evidence.move == capture, "qsearch forwarding");
    // TH06: escaping to an immediately losing exchange is not a rescue.
    setup(s, "r6k/8/8/8/2p5/8/Q7/6K1 w - - 0 1");
    s.threat_from_[0] = 56; s.threat_to_[0] = 8;
    const Move unsafe = parse_uci_move(s.pos_, "a2b3");
    const Move safe = parse_uci_move(s.pos_, "a2b2");
    check(unsafe != Move() && safe != Move(), "escape fixture");
    check(s.addresses_threat(unsafe, 0), "legacy accepts unsafe escape");
    s.params.threat_safe_escape = 1;
    check(!s.addresses_threat(unsafe, 0), "TH06 rejects losing escape");
    check(s.addresses_threat(safe, 0), "TH06 keeps safe escape");
    s.params.threat_safe_escape = 0;
    // TH07: an existing pseudo-defender (king) cannot safely recapture.
    // The added pawn can make the old rook capture unprofitable.
    setup(s, "r6k/3b4/8/8/NK6/8/1P6/8 w - - 0 1");
    s.threat_from_[0] = 56; s.threat_to_[0] = 24;
    const Move defend = parse_uci_move(s.pos_, "b2b3");
    check(defend != Move() && s.pos_.attacked(24, WHITE), "extra defender fixture");
    Position nullpos = s.pos_;
    Undo nullundo;
    nullpos.make_null(nullundo);
    check(see_ge(nullpos, Move(56, 24, CAPTURE), 1), "initial rook capture wins");
    check(!s.addresses_threat(defend, 0), "legacy ignores extra defender");
    s.params.threat_defender_see = 1;
    const auto key = s.pos_.key();
    check(s.addresses_threat(defend, 0), "TH07 accepts exchange-saving extra defender");
    check(s.pos_.key() == key && s.pos_.compute_key() == key, "TH07 leaves board unchanged");
    setup(s, "r6k/3b4/8/8/QK6/8/1P6/8 w - - 0 1");
    s.threat_from_[0] = 56; s.threat_to_[0] = 24;
    check(!s.addresses_threat(parse_uci_move(s.pos_, "b2b3"), 0), "TH07 rejects still-profitable capture");
    s.params.threat_defender_see = 0;
    setup(s, fen);
    s.params.threat_live_cutoff = s.params.threat_lmr = s.params.threat_severity_lmr = 1;
    check(s.threat_lmr_relief(capture, Search::CutoffSource::SearchedMove) == 2, "TH08 major live threat");
    check(s.threat_lmr_relief(capture, Search::CutoffSource::TranspositionTable) == 1, "TH08 TT hint remains conservative");
    check(s.threat_lmr_relief(capture, Search::CutoffSource::None) == 1, "TH08 no evidence");
    setup(s, "r6k/8/8/8/8/8/P7/6K1 b - - 0 1");
    check(s.threat_lmr_relief(parse_uci_move(s.pos_, "a8a2"), Search::CutoffSource::SearchedMove) == 1, "TH08 small threat");
    s.params.threat_see = 1;
    check(s.threat_see_threshold(2, true, true) == -2*s.params.see_q-40, "TH09 bounded relief");
    check(s.threat_see_threshold(2, true, false) == -2*s.params.see_q, "TH09 no unrelated relief");
    check(s.threat_see_threshold(2, false, true) == -2*s.params.see_c, "TH09 no capture relief");
    s.params.threat_live_cutoff = 0;
    check(s.threat_see_threshold(2, true, true) == -2*s.params.see_q, "TH09 requires validated source");
    // End-to-end: a full negamax node actually fails its null move and
    // consumes the live capture from qsearch, not a synthetic TT hint.
    setup(s, "r6k/8/8/8/8/8/Q7/6K1 w - - 0 1");
    s.params.threat_live_cutoff = s.params.threat_ordering = s.params.threat_futility = 1;
    s.params.threat_safe_escape = s.params.threat_defender_see = 1;
    s.params.rfp_max_depth = 0;
    s.after_null_[1] = false;
    s.nmp_min_ply_ = 0;
    check(s.ev_.evaluate(s.pos_) >= 0, "null move fixture static score");
    const auto original = s.pos_.fen();
    s.negamax(4, -1, 0, 1);
    check(s.threat_from_[1] == 56 && s.threat_to_[1] == 8, "end-to-end live threat reaches parent");
    check(s.pos_.fen() == original && s.pos_.key() == s.pos_.compute_key(), "end-to-end board restored");
    std::cout << checks << " threat-v2 checks passed\n";
    return 0;
  } catch (const std::exception& e) {
    std::cerr << "FAIL check " << checks << ": " << e.what() << '\n';
    return 1;
  }
}
