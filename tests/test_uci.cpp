// UCI protocol tests: drives bt::Uci in-process with a thread-safe output buffer.
#include <chrono>
#include <cstdio>
#include <mutex>
#include <sstream>
#include <string>
#include <thread>
#include <vector>
#include "uci.hpp"
using namespace bt;
using namespace std::chrono;

namespace bt {
struct SearchTestAccess {
  static void seed_history(Search& s) {
    s.history_[WHITE][1][2] = 1234;
    s.params.pawn_hist = 1;
    s.apply_params();
    s.pawn_history_[0] = 4321;
  }
  static bool histories_clear(const Search& s) {
    return s.history_[WHITE][1][2] == 0 &&
           (s.pawn_history_.empty() || s.pawn_history_[0] == 0);
  }
};
struct UciTestAccess {
  static void seed_helper(Uci& uci) {
    if (uci.helpers_.empty()) {
      uci.helpers_.push_back(std::make_unique<Search>(1));
      uci.helpers_.back()->set_helper(1);
    }
    SearchTestAccess::seed_history(*uci.helpers_.front());
  }
  static bool helper_histories_clear(const Uci& uci) {
    return uci.helpers_.empty() || SearchTestAccess::histories_clear(*uci.helpers_.front());
  }
  static int diag_no_lmr(const Uci& uci) { return uci.search_.params.diag_no_lmr; }
  static int diag_no_nmp(const Uci& uci) { return uci.search_.params.diag_no_nmp; }
  static int diag_no_ttcut(const Uci& uci) { return uci.search_.params.diag_no_ttcut; }
  static int cont4(const Uci& uci) { return uci.search_.params.cont4; }
  static bool lazy_accumulator(const Uci& uci) { return uci.search_.ev_.lazy_accumulator(); }
  static int final_lmr_reduction(const Uci& uci) {
    return detail::finalize_lmr_reduction(3, false, false, false, false, uci.search_.params.diag_no_lmr);
  }
};
}  // namespace bt

static int fails = 0;
static void check(bool ok, const std::string& what) {
  std::printf("%s %s\n", ok ? "ok  " : "FAIL", what.c_str());
  if (!ok) ++fails;
}

// stringbuf whose writes and reads are serialised, so tests can inspect output mid-search.
class SyncBuf : public std::stringbuf {
 public:
  std::string take() {
    std::lock_guard<std::recursive_mutex> lk(m_);
    std::string s = str();
    str("");
    return s;
  }
 protected:
  std::streamsize xsputn(const char* s, std::streamsize n) override {
    std::lock_guard<std::recursive_mutex> lk(m_);
    return std::stringbuf::xsputn(s, n);
  }
  int_type overflow(int_type c) override {
    std::lock_guard<std::recursive_mutex> lk(m_);
    return std::stringbuf::overflow(c);
  }
 private:
  std::recursive_mutex m_;  // xsputn may call overflow internally
};

static std::vector<std::string> lines(const std::string& s) {
  std::vector<std::string> v;
  std::istringstream is(s);
  for (std::string l; std::getline(is, l);) v.push_back(l);
  return v;
}
static std::string bestmove(const std::string& out) {
  for (auto& l : lines(out))
    if (l.rfind("bestmove ", 0) == 0) return l.substr(9, l.find(' ', 9) == std::string::npos ? std::string::npos : l.find(' ', 9) - 9);
  return "";
}
static std::string pondermove(const std::string& out) {
  for (auto& l : lines(out)) {
    if (l.rfind("bestmove ", 0) != 0) continue;
    const auto at = l.find(" ponder ");
    if (at == std::string::npos) return "";
    const auto start = at + 8;
    const auto end = l.find(' ', start);
    return l.substr(start, end == std::string::npos ? std::string::npos : end - start);
  }
  return "";
}
static bool has(const std::string& out, const std::string& needle) { return out.find(needle) != std::string::npos; }

int main() {
  SyncBuf buf;
  std::ostream os(&buf);
  Uci uci(os);

  uci.command("uci");
  std::string out = buf.take();
  check(has(out, "id name Blackthink") && has(out, "id author") && lines(out).back() == "uciok", "uci handshake");
  check(has(out, std::string("id name ") + ENGINE_NAME),
        std::string("engine identifies itself as ") + ENGINE_NAME);
  uci.command("isready");
  check(buf.take() == "readyok\n", "isready -> readyok");
  check(has(out, "option name Hash type spin default 16") && has(out, "option name Clear Hash type button"), "Hash options advertised");
  check(has(out, "option name LazyAccumulator type check default false"), "lazy accumulator is advertised disabled by default");
  check(has(out, "option name DiagVerifyAcc type check default false"),
        "accumulator verification is advertised disabled by default");
  uci.command("setoption name DiagVerifyAcc value true");
  uci.command("accmismatch");
  check(buf.take() == "info string accmismatch 0\\n",
        "DiagVerifyAcc can be enabled and accmismatch reports its counter");
  uci.command("setoption name DiagVerifyAcc value false");
  uci.command("setoption name LazyAccumulator value true");
  check(UciTestAccess::lazy_accumulator(uci), "LazyAccumulator option reaches the evaluator");
  uci.command("setoption name LazyAccumulator value false");
  check(!UciTestAccess::lazy_accumulator(uci), "LazyAccumulator option restores eager mode");
  check(has(out, "option name DiagRootTrace type spin default 0") &&
            has(out, "option name DiagNoLMR type spin default 0") &&
            has(out, "option name DiagNoNMP type spin default 0") &&
            has(out, "option name DiagNoTTCut type spin default 0") &&
            has(out, "option name ContHist4 type spin default 0") &&
            has(out, "option name LowPlyHist type spin default 0") &&
            has(out, "option name PawnHist type spin default 0") &&
            has(out, "option name PawnHistWeight type spin default 1"),
        "new isolated search options are advertised disabled by default");
  uci.command("setoption name Hash value 32");
  uci.command("setoption name Clear Hash");
  uci.command("setoption name Move Overhead value 50");
  uci.command("setoption name Ponder value true");
  uci.command("ucinewgame");
  check(buf.take().empty(), "setoption / ucinewgame are silent");
  uci.command("setoption name ContHist4 value 1");
  check(UciTestAccess::cont4(uci) == 1, "ContHist4 UCI option enables four-ply context");
  uci.command("setoption name ContHist4 value 0");
  check(UciTestAccess::cont4(uci) == 0, "ContHist4 UCI option restores two-table mode");
  uci.command("setoption name DiagNoNMP value 1");
  uci.command("setoption name DiagNoTTCut value 1");
  check(UciTestAccess::diag_no_nmp(uci) == 1 && UciTestAccess::diag_no_ttcut(uci) == 1,
        "DiagNoNMP and DiagNoTTCut reach their search controls");
  uci.command("setoption name DiagNoNMP value 0");
  uci.command("setoption name DiagNoTTCut value 0");
  check(UciTestAccess::diag_no_nmp(uci) == 0 && UciTestAccess::diag_no_ttcut(uci) == 0,
        "DiagNoNMP and DiagNoTTCut restore to default");
  uci.command("setoption name DiagNoLMR value 1");
  check(UciTestAccess::diag_no_lmr(uci) == 1 && UciTestAccess::final_lmr_reduction(uci) == 0,
        "DiagNoLMR UCI option reaches the final no-reduction decision");
  uci.command("setoption name DiagNoLMR value 0");
  check(UciTestAccess::diag_no_lmr(uci) == 0 && UciTestAccess::final_lmr_reduction(uci) == 3,
        "DiagNoLMR can be restored to default reduction");

  // Evaluator identity changes must invalidate persistent Lazy-SMP helper histories as well.
  UciTestAccess::seed_helper(uci);
  uci.command("setoption name EvalFile value <empty>");
  check(UciTestAccess::helper_histories_clear(uci),
        "EvalFile transition clears persistent helper history");
  UciTestAccess::seed_helper(uci);
  uci.command("setoption name EvalMode value hybrid");
  check(UciTestAccess::helper_histories_clear(uci),
        "EvalMode transition clears persistent helper history");
  uci.command("setoption name EvalMode value nnue");  // restore the default mode for the remaining protocol tests

  // position + go depth: legal bestmove and complete info lines
  uci.command("position startpos moves e2e4 e7e5 g1f3");
  uci.command("go depth 4");
  uci.wait();
  out = buf.take();
  std::string bm = bestmove(out);
  const std::string pm = pondermove(out);
  check(!pm.empty(), "depth-4 bestmove includes a ponder move from the same search");
  {
    Position p;
    Undo u;
    for (const char* s : {"e2e4", "e7e5", "g1f3"}) p.make(parse_uci_move(p, s), u);
    const Move best = parse_uci_move(p, bm);
    check(!(best == Move()), "bestmove after position/moves is legal for Black: " + bm);
    if (!(best == Move()) && !pm.empty()) {
      p.make(best, u);
      check(!(parse_uci_move(p, pm) == Move()), "ponder move is legal after the reported bestmove: " + pm);
    }
  }
  bool info_ok = false;
  for (auto& l : lines(out))
    if (l.rfind("info depth 4 ", 0) == 0 && has(l, " seldepth ") && has(l, " score cp ") && has(l, " nodes ") &&
        has(l, " nps ") && has(l, " time ") && has(l, " pv ")) info_ok = true;
  check(info_ok && has(out, " hashfull "), "info line has depth/seldepth/score/nodes/nps/hashfull/time/pv");
  check(!has(out, "info string btroot "), "DiagRootTrace is silent in the default UCI search");
  uci.command("setoption name DiagRootTrace value 1");
  uci.command("position startpos");
  uci.command("go depth 1");
  uci.wait();
  out = buf.take();
  check(has(out, "info string btroot ") && has(out, " firstdepth ") && has(out, " researches "),
        "DiagRootTrace is reachable through UCI when explicitly enabled");
  uci.command("setoption name DiagRootTrace value 0");
  // Depth-1 PVs need not contain a ponder move; this is checked on the depth-4 search above.

  // fen + mate score reporting
  uci.command("position fen 6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1");
  uci.command("go depth 3");
  uci.wait();
  out = buf.take();
  check(bestmove(out) == "d1d8" && has(out, "score mate 1"), "mate in 1 reported as 'score mate 1'");
  uci.command("position fen 6k1/8/8/8/8/1r6/r7/6K1 w - - 0 1");  // every White move is met by Rb1#
  uci.command("go depth 3");
  uci.wait();
  out = buf.take();
  check(has(out, "score mate -1"), "being mated reported as 'score mate -1'");

  // no legal move
  uci.command("position fen 7k/5Q2/6K1/8/8/8/8/8 b - - 0 1");
  uci.command("go depth 3");
  uci.wait();
  check(has(buf.take(), "bestmove 0000"), "stalemate: bestmove 0000");

  // repetition through the UCI move list (threefold available for White)
  uci.command("position fen 6k1/8/8/7q/8/8/8/1K6 b - - 6 50 moves g8h8 b1a1 h8g8 a1b1 g8h8 b1a1 h8g8");
  uci.command("go depth 5");
  uci.wait();
  out = buf.take();
  check(bestmove(out) == "a1b1" && has(out, "score cp 0"), "threefold repetition found via move history");

  // searchmoves
  uci.command("position startpos");
  uci.command("go depth 3 searchmoves h2h3 a2a3");
  uci.wait();
  bm = bestmove(buf.take());
  check(bm == "h2h3" || bm == "a2a3", "searchmoves respected: " + bm);

  // movetime
  auto t0 = steady_clock::now();
  uci.command("go movetime 300");
  uci.wait();
  auto ms = duration_cast<milliseconds>(steady_clock::now() - t0).count();
  check(!bestmove(buf.take()).empty() && ms >= 200 && ms <= 400, "go movetime 300 took " + std::to_string(ms) + " ms");

  // clock
  t0 = steady_clock::now();
  uci.command("go wtime 3000 btime 3000 winc 100 binc 100");
  uci.wait();
  ms = duration_cast<milliseconds>(steady_clock::now() - t0).count();
  check(!bestmove(buf.take()).empty() && ms < 1000, "go wtime 3000 returns in " + std::to_string(ms) + " ms");

  // clock with movestogo (classical "40 moves in X" controls)
  t0 = steady_clock::now();
  uci.command("go wtime 4000 btime 4000 movestogo 2");
  uci.wait();
  ms = duration_cast<milliseconds>(steady_clock::now() - t0).count();
  check(!bestmove(buf.take()).empty() && ms < 1400, "go movestogo 2 stays within ~1/3 of the clock (" + std::to_string(ms) + " ms)");

  // nodes
  uci.command("go nodes 2000");
  uci.wait();
  check(!bestmove(buf.take()).empty(), "go nodes");

  // infinite: no bestmove before stop; isready answered during search
  uci.command("go infinite");
  std::this_thread::sleep_for(milliseconds(200));
  uci.command("isready");
  std::this_thread::sleep_for(milliseconds(50));
  out = buf.take();
  check(bestmove(out).empty() && has(out, "readyok"), "go infinite: readyok during search, no bestmove before stop");
  uci.command("stop");
  check(!bestmove(buf.take()).empty(), "stop produces bestmove");

  // ponder: even a finished search must wait for ponderhit
  uci.command("go ponder depth 2 wtime 10000 btime 10000");
  std::this_thread::sleep_for(milliseconds(200));
  check(bestmove(buf.take()).empty(), "go ponder: no bestmove before ponderhit");
  uci.command("ponderhit");
  uci.wait();
  check(!bestmove(buf.take()).empty(), "ponderhit releases bestmove");
  uci.command("go ponder wtime 10000 btime 10000");
  std::this_thread::sleep_for(milliseconds(100));
  uci.command("stop");
  check(!bestmove(buf.take()).empty(), "stop during ponder produces bestmove");

  // ponderhit may arrive before the search worker is scheduled. It must not be overwritten.
  int immediate_hits = 0;
  for (int i = 0; i < 10; ++i) {
    uci.command("go ponder depth 1 wtime 1000 btime 1000");
    uci.command("ponderhit");
    std::this_thread::sleep_for(milliseconds(50));
    if (!bestmove(buf.take()).empty()) ++immediate_hits;
    uci.command("stop");
    buf.take();
  }
  check(immediate_hits == 10, "immediate ponderhit: " + std::to_string(immediate_hits) + "/10 results before stop");

  // new go while searching: previous search is stopped and still answers
  uci.command("go infinite");
  std::this_thread::sleep_for(milliseconds(50));
  uci.command("go depth 2");
  uci.wait();
  int count = 0;
  for (auto& l : lines(buf.take())) count += l.rfind("bestmove", 0) == 0;
  check(count == 2, "go during search: one bestmove per go (" + std::to_string(count) + ")");

  // robustness
  uci.command("position fen not a fen");
  check(has(buf.take(), "info string invalid fen"), "invalid fen reported");
  uci.command("position startpos moves e2e4 e2e4");
  check(has(buf.take(), "illegal move"), "illegal move in list reported");
  uci.command("d");
  check(has(buf.take(), "rnbqkbnr/pppppppp/8/8/4P3"), "illegal move: legal prefix kept");
  uci.command("foo bar");
  check(has(buf.take(), "unknown command"), "unknown command reported");
  uci.command("");
  check(buf.take().empty(), "empty line ignored");
  check(!uci.command("quit"), "quit ends loop");

  // loop(): quit while searching still outputs bestmove and returns
  {
    SyncBuf b2;
    std::ostream o2(&b2);
    Uci u2(o2);
    std::istringstream in("uci\nisready\nposition startpos\ngo infinite\nquit\n");
    u2.loop(in);
    out = b2.take();
    check(has(out, "uciok") && has(out, "readyok") && has(out, "bestmove"), "loop: quit during search");
  }

  std::printf(fails ? "%d FAILED\n" : "all passed\n", fails);
  return fails ? 1 : 0;
}
