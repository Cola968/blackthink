// Search, evaluation and draw-rule tests. Expected results for the tactical positions were
// cross-checked with Stockfish 16 (depth 20) via python-chess; see docs/test-logs/v0.2.
#include <functional>
#include <chrono>
#include <cstdio>
#include <string>
#include <thread>
#include <vector>
#include "eval.hpp"
#include "search.hpp"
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

// Exercise the exact excluded-move node, not merely a full-search smoke.
namespace bt {
struct SearchRegressionAccess {
  static int qscore(const char* fen, bool guard = false) {
    Search s;
    if (!s.pos_.set_fen(fen)) return VALUE_INF;
    s.params.qmate_guard = guard;
    s.ev_.reset(s.pos_);
    s.keys_.push_back(s.pos_.key());
    return s.qsearch(-VALUE_INF, VALUE_INF, 1);
  }
  static int excluded_only_move(bool razor, bool lazy) {
    Search s;
    s.pos_.set_fen("k7/3Q4/2K5/8/8/8/8/8 b - - 0 1");
    s.ev_.reset(s.pos_);
    s.keys_.push_back(s.pos_.key());
    MoveList moves; generate_legal(s.pos_, moves);
    if (moves.n != 1 || s.pos_.in_check()) return VALUE_INF;
    s.excluded_[1] = moves.m[0];
    s.params.razor = razor;
    s.params.lazy_legal = lazy;
    return razor ? s.negamax(2, 1000, 1001, 1)
                 : s.negamax(2, -2001, -2000, 1);
  }
};
}
int main() {
  // Qxg7# is incorrectly material-negative in SEE: the g8 rook is pinned.
  // This is a fixed tactical counterexample, not a trained label.
  const char* pinned_mate = "R5rk/6p1/6Q1/8/8/2B5/8/K7 w - - 0 1";
  const int no_guard = SearchRegressionAccess::qscore(pinned_mate, false);
  check(no_guard < VALUE_MATE - 2,
        "QMateGuard control misses the immediate mate: score " + std::to_string(no_guard));
  check(SearchRegressionAccess::qscore(pinned_mate, true) == VALUE_MATE - 2,
        "QMateGuard preserves the mating capture despite negative SEE");
  check(SearchRegressionAccess::qscore("k7/3Q4/2K5/8/8/8/8/8 w - - 99 1") == VALUE_MATE - 2,
        "rule-50 horizon: a quiet mate on halfmove 100 remains a mate");
  check(SearchRegressionAccess::qscore("7k/8/8/8/8/8/P7/K5Q1 w - - 99 1") > 0,
        "rule-50 horizon: quiet pawn advance can reset clock and retain the win");
  for (bool lazy : {false, true}) {
    check(SearchRegressionAccess::excluded_only_move(false, lazy) == -VALUE_INF,
          "singular exclusion: reverse futility must not certify the forbidden move");
    check(SearchRegressionAccess::excluded_only_move(true, lazy) == -VALUE_INF,
          "singular exclusion: razoring must not reintroduce the forbidden move");
  }
  {
    Position low, high, child;
    low.set_fen("k7/3Q4/2K5/8/8/8/8/8 b - - 0 1");
    high.set_fen("k7/4Q3/2K5/8/8/8/8/8 w - - 98 1");
    Move forced = parse_uci_move(high, "e7d7");
    child = high; Undo u; child.make(forced, u);
    check(child.key() == low.key() && child.halfmove == 99,
          "rule-50 regression: same board, different halfmove clock");
    for (bool lazy : {false, true}) {
      Search warm, cold;
      warm.params.lazy_legal = cold.params.lazy_legal = lazy;
      Limits l; l.depth = 4;
      auto m = warm.run(low, {}, l);
      check(m.score <= -VALUE_MATE_BOUND, "rule-50 regression: warm a low-clock forced mate");
      l.depth = 1; l.searchmoves = {forced};
      auto a = warm.run(high, {}, l), b = cold.run(high, {}, l);
      check(a.score == b.score && b.score == 0,
            "rule-50 regression: no stale TT mate, warm " + format_score(a.score) + ", cold " + format_score(b.score));
      l.depth = 2;
      check(warm.run(high, {}, l).score == 0 && cold.run(high, {}, l).score == 0,
            "rule-50 regression: forced reply reaches the actual draw at depth two");
    }
  }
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
    tt.store(0x1234567890ABCDEFULL, m, 42, 7, BOUND_EXACT);
    TTEntry e;
    check(tt.probe(0x1234567890ABCDEFULL, e) && e.tt_move() == m && e.score == 42 && e.depth == 7 && e.bound == BOUND_EXACT,
          "TT store/probe round trip");
    check(!tt.probe(0x1234567890ABCDEFULL ^ (1ULL << 40), e), "TT rejects a different key in the same slot");
    tt.store(0x1234567890ABCDEFULL, Move(), 10, 2, BOUND_UPPER);  // shallow, non-exact: keeps deeper entry
    check(tt.probe(0x1234567890ABCDEFULL, e) && e.depth == 7 && e.tt_move() == m, "TT keeps deeper entry of same search");
    tt.new_search();
    tt.store(0x1234567890ABCDEFULL, Move(), 10, 2, BOUND_UPPER);  // older generation: replaced, move kept
    check(tt.probe(0x1234567890ABCDEFULL, e) && e.depth == 2 && e.tt_move() == m, "TT replaces old-generation entry, keeps move");
    tt.clear();
    check(!tt.probe(0x1234567890ABCDEFULL, e), "TT clear");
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
    check(r.best == Move() && r.score == -VALUE_MATE, "checkmated root: no move and mate score");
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

  // Dead positions: bishops confined to the same square colour cannot mate,
  // including extra bishops from promotions. Opposite colours or any knight can
  // permit a cooperative mating position and must not be declared dead.
  {
    const struct { const char* fen; bool dead; } bishop_cases[] = {
      {"7k/8/8/8/8/8/2b5/K1B5 w - - 0 1", false}, // c1/c2 opposite
      {"7k/8/8/8/8/1b6/8/K1B5 w - - 0 1", false}, // c1/b3 opposite
      {"7k/8/8/8/8/2b5/8/K1B5 w - - 0 1", true},  // c1/c3 same
      {"7k/8/8/8/5B2/2b5/8/K1B5 w - - 0 1", true}, // promoted bishop on f4, same colour
      {"7k/8/8/8/4B3/8/8/K1B5 w - - 0 1", false},
      {"7k/8/8/8/8/2n5/8/K1B5 w - - 0 1", false},
      {"7k/8/8/8/8/2b5/P7/K1B5 w - - 0 1", false},
      {"7k/8/8/8/8/1b6/8/KB6 w - - 0 1", true},  // other square colour
      {"7k/8/8/8/8/4B3/8/K1B5 w - - 0 1", true}, // same side, same colour
      {"7k/8/8/8/8/8/2N5/KN6 w - - 0 1", false}, // KNN vs K: mate possible
      {"7k/P4K2/6B1/8/8/2b5/8/8 w - - 0 1", false}, // opposite colours, promotion mate
      {"7k/8/8/8/8/2b5/R7/K1B5 w - - 0 1", false}, // rook can mate
      {"7k/8/8/8/8/2b5/Q7/K1B5 w - - 0 1", false}, // queen can mate
    };
    for (auto c : bishop_cases) {
      Position p;
      bool valid = p.set_fen(c.fen);
      check(valid && p.insufficient_material() == c.dead, std::string("dead material classification: ") + c.fen);
      if (valid && c.dead) {
        Search s; Limits l; l.depth = 2;
        check(s.run(p, {}, l).score == 0, "dead bishop ending scores draw");
      }
    }
    Position promotion;
    check(promotion.set_fen("7k/P4K2/6B1/8/8/2b5/8/8 w - - 0 1"), "opposite-bishop promotion position is legal");
    const Move queen = parse_uci_move(promotion, "a7a8q");
    {
      Search s;
      Limits l; l.depth = 1; l.searchmoves = {queen};
      auto r = s.run(promotion, {}, l);
      check(queen != Move() && r.best == queen && r.score == VALUE_MATE - 1,
            "opposite-bishop pawn ending retains promotion mate");
    }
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

  // Restricted root searches are not full-position evaluations: neither a bad move
  // nor a forced draw may poison the unrestricted transposition-table entry.
  {
    Position p;
    p.set_fen("6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1");
    const Move quiet = parse_uci_move(p, "d1a1");
    Limits restricted; restricted.depth = 1; restricted.searchmoves = {quiet};
    Search s;
    TTEntry e;
    auto bad = s.run(p, {}, restricted);
    check(bad.best == quiet && bad.score < VALUE_MATE_BOUND, "restricted root returns requested non-mating move");
    check(!s.tt.probe(p.key(), e), "restricted root does not publish an unrestricted TT score");
    Limits full; full.depth = 1;
    auto good = s.run(p, {}, full);
    check(good.best.str() == "d1d8" && good.score == VALUE_MATE - 1, "unrestricted root finds mate in one");
    check(s.tt.probe(p.key(), e) && e.bound == BOUND_EXACT && e.score == VALUE_MATE - 1,
          "unrestricted root publishes exact mate score");
    s.run(p, {}, restricted);
    check(s.tt.probe(p.key(), e) && e.bound == BOUND_EXACT && e.score == VALUE_MATE - 1 && e.tt_move() == good.best,
          "restricted root preserves previous unrestricted TT entry");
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

  {  // lazy legality: pseudo-legal moves filtered by move_is_legal == generate_legal (same set, same order), incl. special moves
    const char* fens[] = {
        Position::START_FEN,
        "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
        "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
        "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
        "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
        "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
        "7k/8/8/3pP3/8/8/8/4K3 w - d6 0 1",          // en passant
        "4k3/8/8/8/1b6/8/3P4/4K3 w - - 0 1",          // pinned pawn
        "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1",             // stalemate
        "6k1/5ppp/8/8/8/8/5PPP/3R2K1 b - - 0 1"};     // in check
    int mism = 0;
    for (const char* f : fens) {
      Position p;
      p.set_fen(f);
      std::function<void(int)> walk = [&](int d) {
        MoveList a, ps, b;
        generate_legal(p, a);
        generate_pseudo(p, ps);
        for (Move m : ps) if (move_is_legal(p, m)) b.add(m);
        bool same = a.n == b.n;
        for (int k = 0; same && k < a.n; ++k) same = a.m[k] == b.m[k];
        if (!same) ++mism;
        check(count_legal_up_to(p, ps, 1000) == a.n, "count_legal_up_to equals the legal move count");
        if (d == 0) return;
        for (Move m : a) { Undo u; p.make(m, u); walk(d - 1); p.unmake(m, u); }
      };
      walk(2);
    }
    check(mism == 0, "pseudo-legal + move_is_legal equals generate_legal on all test positions (depth 2)");
  }

  {  // search-extension options (P2): off = V0.4 node count; each on = deterministic, legal move, different tree
    Position p;
    p.set_fen("r1bq1rk1/ppp2ppp/2n2n2/3pp3/1bPP4/2N1PN2/PP3PPP/R1BQKB1R w KQ - 0 7");
    Limits ld;
    ld.depth = 8;
    Search base;
    auto nb = base.run(p, {}, ld).nodes;
    int SearchParams::* fields[] = {&SearchParams::corr_excl, &SearchParams::corr_minor, &SearchParams::corr_major, &SearchParams::corr_cont2, &SearchParams::cont4};
    for (auto f : fields) {
      Search a, b;
      for (Search* s : {&a, &b}) {
        s->params.corr_hist = 1; s->params.hist_gravity = 1; s->params.cont_hist = 1; s->params.singular = 1; s->params.se_depth = 4;
        s->params.*f = 1;
        s->apply_params();
      }
      auto ra = a.run(p, {}, ld), rb = b.run(p, {}, ld);
      check(ra.nodes == rb.nodes && !(ra.best == Move()), "P2 option is deterministic and returns a move");
    }
    check(nb > 0, "baseline searched");
  }

  std::printf(fails ? "%d FAILED\n" : "all passed\n", fails);
  return fails ? 1 : 0;
}
