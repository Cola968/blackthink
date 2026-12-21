#include "uci.hpp"
#include <algorithm>
#include <chrono>
#include <iostream>
#include <sstream>
#include <filesystem>
#ifdef _WIN32
#include <windows.h>
#endif
#include "eval.hpp"
#include "see.hpp"

namespace bt {
namespace {
struct Tunable { const char* name; int SearchParams::*field; int def, lo, hi; };
const std::vector<Tunable>& tunables() {
  static const std::vector<Tunable> t = {
      {"RFPMargin", &SearchParams::rfp_margin, 80, 0, 400},     {"RFPDepth", &SearchParams::rfp_max_depth, 6, 0, 12},
      {"NMPBase", &SearchParams::nmp_base, 3, 1, 8},             {"NMPDiv", &SearchParams::nmp_div, 6, 1, 32},
      {"NMPMinDepth", &SearchParams::nmp_min_depth, 3, 2, 12},   {"LMRBase", &SearchParams::lmr_base, 75, 0, 300},
      {"LMRDiv", &SearchParams::lmr_div, 225, 50, 600},          {"AspDelta", &SearchParams::asp_delta, 25, 5, 200},
      {"HistGravity", &SearchParams::hist_gravity, 1, 0, 1},
      {"Futility", &SearchParams::futility, 1, 0, 1},
      {"SEEPrune", &SearchParams::see_prune, 1, 0, 1},
      {"FutMargin", &SearchParams::fut_margin, 110, 0, 600},
      {"SEEQ", &SearchParams::see_q, 60, 0, 300},
      {"SEEC", &SearchParams::see_c, 100, 0, 400},
      {"RazorMargin", &SearchParams::razor_margin, 250, 0, 800},
      {"TM07", &SearchParams::tm07, 0, 0, 1},
      {"GuardKingPressure", &SearchParams::guard_king_pressure, 0, 0, 2},
      {"GuardRootLMR", &SearchParams::guard_root_lmr, 0, 0, 1},
      {"ThreatFutility", &SearchParams::threat_futility, 0, 0, 1},
      {"ThreatLMR", &SearchParams::threat_lmr, 0, 0, 1},
      {"ThreatOrdering", &SearchParams::threat_ordering, 0, 0, 1},
      {"ContHist", &SearchParams::cont_hist, 0, 0, 1},
      {"ContHist4", &SearchParams::cont4, 0, 0, 1},
      {"LmrHist", &SearchParams::lmr_hist, 0, 0, 1},
      {"CorrHist", &SearchParams::corr_hist, 0, 0, 1},
      {"CorrHistMode", &SearchParams::corr_hist_mode, 0, 0, 3},
      {"LowPlyHist", &SearchParams::low_ply_hist, 0, 0, 1},
      {"PawnHist", &SearchParams::pawn_hist, 0, 0, 1},
      {"PawnHistWeight", &SearchParams::pawn_hist_weight, 1, 0, 4},
      {"DiagRootTrace", &SearchParams::diag_root_trace, 0, 0, 1},
      {"DiagNoNMP", &SearchParams::diag_no_nmp, 0, 0, 1},
      {"DiagNoLMR", &SearchParams::diag_no_lmr, 0, 0, 1},
      {"DiagNoTTCut", &SearchParams::diag_no_ttcut, 0, 0, 1},
      {"CorrExcl", &SearchParams::corr_excl, 0, 0, 1},
      {"CorrMinor", &SearchParams::corr_minor, 0, 0, 1},
      {"CorrMajor", &SearchParams::corr_major, 0, 0, 1},
      {"CorrCont2", &SearchParams::corr_cont2, 0, 0, 1},
      {"LmrAdapt", &SearchParams::lmr_adapt, 0, 0, 1},
      {"Singular", &SearchParams::singular, 1, 0, 1},
      {"IIR", &SearchParams::iir, 0, 0, 1},
      {"LMP", &SearchParams::lmp, 0, 0, 1},
      {"Razor", &SearchParams::razor, 0, 0, 1},
      {"ProbCut", &SearchParams::probcut, 0, 0, 1},
      {"HistPrune", &SearchParams::hist_prune, 0, 0, 1},
      {"QDelta", &SearchParams::qdelta, 0, 0, 1},
      {"CaptHist", &SearchParams::capt_hist, 0, 0, 1},
      {"BadCaptOrder", &SearchParams::bad_capt_order, 0, 0, 2},
      {"LmrCut", &SearchParams::lmr_cut, 0, 0, 1},
      {"LmrFrac", &SearchParams::lmr_frac, 0, 0, 1},
      {"LiteLegal", &SearchParams::lite_legal, 0, 0, 1},
      {"NMPEvalR", &SearchParams::nmp_eval_r, 0, 0, 1000},
      {"RFPImp", &SearchParams::rfp_improving, 0, 0, 1},
      {"FutLmr", &SearchParams::fut_lmr, 0, 0, 1},
      {"QStaleLazy", &SearchParams::qstale_lazy, 0, 0, 1},
      {"TTEval", &SearchParams::tt_eval, 0, 0, 2},
      {"ImprovingFallback", &SearchParams::improving_fallback, 0, 0, 1},
      {"TMStopPct", &SearchParams::tm_stop_pct, 50, 20, 100},
      {"TMMtg", &SearchParams::tm_mtg, 30, 10, 60},
      {"NodeTM", &SearchParams::node_tm, 0, 0, 1},
      {"LmrDiag", &SearchParams::lmr_diag, 0, 0, 1}};
  return t;
}
const Tunable* find_tunable(const std::string& n) {
  for (const auto& t : tunables())
    if (n == t.name) return &t;
  return nullptr;
}
}  // namespace


Uci::~Uci() { stop_search(); }

void Uci::send(const std::string& s) {
  std::lock_guard<std::mutex> lk(out_mtx_);
  out_ << s << '\n' << std::flush;
}

void Uci::wait() {
  if (thread_.joinable()) thread_.join();
}

void Uci::stop_search() {
  search_.stop = true;
  wait();
}

void Uci::loop(std::istream& in) {
  // std::cin is tied to std::cout by default: every read would flush cout from this thread WITHOUT out_mtx_ while the
  // search thread writes info/bestmove lines. With sync_with_stdio(false) the stream buffer is not thread-safe, so that
  // race duplicated or dropped output lines (observed: a duplicated "bestmove" line, about 1 in 1e5 searches; see
  // docs/V0.5/PIPELINE-REVIEW.md item 11). Output is flushed by send() under the mutex, so the tie is not needed.
  in.tie(nullptr);
  // Release convenience: if no network is loaded yet, use "blackthink.bnn" located next to the executable (never the current directory,
  // never a network from elsewhere). Explicit "setoption name EvalFile" (including empty = classical) still overrides this.
  if (!net_) {
    std::filesystem::path exe_dir;
#ifdef _WIN32
    char buf[4096]; DWORD n = GetModuleFileNameA(nullptr, buf, DWORD(sizeof buf));
    if (n > 0 && n < sizeof buf) exe_dir = std::filesystem::path(std::string(buf, n)).parent_path();
#else
    std::error_code ec; auto p = std::filesystem::read_symlink("/proc/self/exe", ec); if (!ec) exe_dir = p.parent_path();
#endif
    std::error_code ec2; const auto f = exe_dir / "blackthink.bnn";
    if (!exe_dir.empty() && std::filesystem::is_regular_file(f, ec2)) {
      std::string err; net_ = nnue::load_file(f.string(), err);
      if (net_) { search_.ev_.set_network(net_); search_.clear(); }  // silent: nothing may be printed before the UCI handshake
      else autoload_warn_ = "WARNING: blackthink.bnn next to the executable is invalid (" + err + "); using the much weaker classical evaluation";
    } else autoload_warn_ = "WARNING: no blackthink.bnn next to the executable; using the much weaker classical evaluation (setoption name EvalFile selects a network)";
  }
  std::string line;
  while (std::getline(in, line))
    if (!command(line)) return;
  stop_search();  // EOF: behave like quit
}

bool Uci::command(const std::string& line) {
  std::istringstream is(line);
  std::string tok;
  if (!(is >> tok)) return true;
  if (tok == "uci") {
    send(std::string("id name ") + ENGINE_NAME);
    send("id author Blackthink contributors");
    send("option name Hash type spin default " + std::to_string(TranspositionTable::DEFAULT_MB) + " min 1 max " +
         std::to_string(TranspositionTable::MAX_MB));
    send("option name Threads type spin default 1 min 1 max 64");
    send("option name Clear Hash type button");
    send("option name Move Overhead type spin default 30 min 0 max 5000");
    send("option name Ponder type check default false");
    send("option name EvalFile type string default <empty>");
    send("option name OwnBook type check default false");
    send("option name EvalMode type combo default nnue var nnue var hybrid");
    for (const auto& o : tunables())
      send(std::string("option name ") + o.name + " type spin default " + std::to_string(o.def) + " min " + std::to_string(o.lo) + " max " +
           std::to_string(o.hi));
    send("uciok");
  } else if (tok == "isready") {
    if (!autoload_warn_.empty() && !net_) send("info string " + autoload_warn_);  // N6 RC2: never fall back to classical evaluation silently
    autoload_warn_.clear();
    send("readyok");
  } else if (tok == "ucinewgame") {
    stop_search();
    search_.clear();
    for (auto& h : helpers_) h->clear();
    pos_ = Position();
    history_.clear();
  } else if (tok == "setoption") {
    stop_search();  // options (e.g. Hash) must not change under a running search
    cmd_setoption(is);
  } else if (tok == "position") {
    stop_search();
    cmd_position(is);
  } else if (tok == "go") {
    stop_search();
    cmd_go(is);
  } else if (tok == "stop") {
    stop_search();
  } else if (tok == "ponderhit") {
    search_.ponderhit();
  } else if (tok == "quit") {
    stop_search();
    return false;
  } else if (tok == "debug" || tok == "register") {
    // accepted, no effect
  } else if (tok == "d") {  // non-standard helpers below
    send("info string fen " + pos_.fen());
  } else if (tok == "eval") {
    Evaluator e;
    e.set_network(net_);
    e.set_hybrid(search_.ev_.hybrid());
    e.reset(pos_);
    send("info string eval " + std::to_string(e.evaluate(pos_)) + " (side to move, " + (net_ ? (e.hybrid() ? "NNUE+classical" : "NNUE") : "classical") + ")");
    if (net_) send("info string eval classical " + std::to_string(evaluate(pos_)) + " (side to move)");
  } else if (tok == "accmismatch") {  // diagnostic: incremental-vs-refresh accumulator mismatches counted since DiagVerifyAcc was enabled
    send("info string accmismatch " + std::to_string(Evaluator::verify_mismatches()));
  } else if (tok == "see") {  // diagnostic: exact static exchange value of a legal move
    std::string mv;
    is >> mv;
    Position p = pos_;
    Move m = parse_uci_move(p, mv);
    send(m == Move() ? "info string see illegal move" : "info string see " + std::to_string(see_value(p, m)));
  } else if (tok == "perft") {
    int d = 1;
    is >> d;
    Position p = pos_;
    send("info string perft " + std::to_string(d) + " " + std::to_string(perft(p, d)));
  } else if (tok == "bench") {
    int d = 5;
    is >> d;
    std::ostringstream o;
    bench(o, d, net_, &search_.params);
    std::lock_guard<std::mutex> lk(out_mtx_);
    out_ << o.str() << std::flush;
  } else {
    send("info string unknown command: " + line);
  }
  return true;
}

void Uci::cmd_setoption(std::istringstream& is) {
  std::string tok, name, value;
  bool in_value = false;
  is >> tok;  // "name"
  while (is >> tok) {
    if (tok == "value") { in_value = true; continue; }
    std::string& dst = in_value ? value : name;
    dst += (dst.empty() ? "" : " ") + tok;
  }
  if (name == "OwnBook") {
    if (value != "false") send("info string OwnBook unavailable in N5");
  } else if (name == "Move Overhead") {
    try { move_overhead_ = std::clamp(std::stoi(value), 0, 5000); } catch (...) {}
  } else if (name == "Hash") {
    try {
      search_.tt.resize(std::size_t(std::clamp(std::stoll(value), 1LL, (long long)TranspositionTable::MAX_MB)));
    } catch (const std::bad_alloc&) {
      search_.tt.resize(TranspositionTable::DEFAULT_MB);
      send("info string Hash allocation failed, using default size");
    } catch (...) {}
  } else if (name == "DiagVerifyAcc") {
    Evaluator::set_verify(value == "true" || value == "1");
  } else if (name == "Threads") {
    try { threads_ = int(std::clamp(std::stoi(value), 1, 64)); } catch (...) {}
  } else if (name == "Clear Hash") {
    search_.tt.clear();
  } else if (name == "EvalMode") {
    if (value == "nnue" || value == "hybrid") {
      const bool hybrid = value == "hybrid";
      if (search_.ev_.hybrid() != hybrid) {
        search_.ev_.set_hybrid(hybrid);
        search_.clear();  // old evaluator TT bounds and learned history are invalid
        for (auto& h : helpers_) h->clear();  // persistent helpers retain private learned histories across searches
      }
    } else send("info string EvalMode: unknown value " + value);
  } else if (const Tunable* t = find_tunable(name)) {
    try {
      const int previous = search_.params.*(t->field);
      search_.params.*(t->field) = std::clamp(std::stoi(value), t->lo, t->hi);
      if ((name != "TM07") && previous != search_.params.*(t->field)) {
        search_.clear();
        for (auto& h : helpers_) h->clear();
      }
      search_.apply_params();
    } catch (...) {}
  } else if (name == "EvalFile") {
    // Empty (or "<empty>") selects the classical evaluation. A file that fails validation is rejected and the
    // engine stays on the classical evaluation: never a crash, never a half-loaded network.
    net_.reset();
    autoload_warn_.clear();  // an explicit EvalFile choice (also empty = classical) replaces the autoload warning
    if (!value.empty() && value != "<empty>") {
      std::string err;
      net_ = nnue::load_file(value, err);
      if (!net_) send("info string EvalFile rejected, using classical evaluation: " + err);
      else send("info string EvalFile loaded: hidden " + std::to_string(net_->hidden));
    }
    search_.ev_.set_network(net_);
    // Reloading the same path or falling back to classical changes score identity.
    search_.clear();
    for (auto& h : helpers_) h->clear();  // discard private histories learned under the previous evaluator
  }
  // "Ponder" only tells us the GUI may send "go ponder"; nothing to store.
}

void Uci::cmd_position(std::istringstream& is) {
  std::string tok, fen;
  is >> tok;
  Position p;
  if (tok == "fen") {
    while (is >> tok && tok != "moves") fen += (fen.empty() ? "" : " ") + tok;
    if (!p.set_fen(fen)) { send("info string invalid fen: " + fen); return; }
  } else if (tok == "startpos") {
    is >> tok;  // optional "moves"
  } else {
    send("info string invalid position command");
    return;
  }
  std::vector<U64> hist;
  if (tok == "moves") {
    while (is >> tok) {
      Move m = parse_uci_move(p, tok);
      if (m == Move()) { send("info string illegal move ignored (and rest): " + tok); break; }
      hist.push_back(p.key());
      Undo u;
      p.make(m, u);
    }
  }
  pos_ = p;
  history_ = std::move(hist);
}

void Uci::cmd_go(std::istringstream& is) {
  Limits lim;
  lim.move_overhead = move_overhead_;
  std::string tok;
  auto num = [&] { long long v = 0; is >> v; return v; };
  while (is >> tok) {
    if (tok == "wtime") lim.time[WHITE] = int(std::max(0LL, num()));
    else if (tok == "btime") lim.time[BLACK] = int(std::max(0LL, num()));
    else if (tok == "winc") lim.inc[WHITE] = int(std::max(0LL, num()));
    else if (tok == "binc") lim.inc[BLACK] = int(std::max(0LL, num()));
    else if (tok == "movestogo") lim.movestogo = int(num());
    else if (tok == "depth") lim.depth = int(std::max(1LL, num()));
    else if (tok == "nodes") lim.nodes = std::uint64_t(std::max(1LL, num()));
    else if (tok == "movetime") lim.movetime = int(std::max(0LL, num()));
    else if (tok == "mate") lim.mate = int(num());
    else if (tok == "infinite") lim.infinite = true;
    else if (tok == "ponder") lim.ponder = true;
    else if (tok == "searchmoves") {
      // move tokens continue until the next keyword
      std::streampos p;
      while (p = is.tellg(), is >> tok) {
        Move m = parse_uci_move(pos_, tok);
        if (m == Move()) { is.clear(); is.seekg(p); break; }
        lim.searchmoves.push_back(m);
      }
    }
  }
  search_.stop = false;
  search_.prepare_clock(lim.ponder);
  Position pos = pos_;
  std::vector<U64> hist = history_;
  // Lazy SMP: helpers search the same position through the shared table and are stopped when the main search is done. Fixed-node, mate and
  // restricted-root searches stay single-threaded so their node budget and searchmoves semantics are preserved.
  const bool smp = threads_ > 1 && !lim.nodes && lim.mate <= 0 && lim.searchmoves.empty();
  if (smp) {
    while (int(helpers_.size()) < threads_ - 1) helpers_.push_back(std::make_unique<Search>(1));
    for (int i = 0; i < threads_ - 1; ++i) {
      Search& h = *helpers_[std::size_t(i)];
      h.set_helper(i + 1);
      h.params = search_.params;
      h.apply_params();
      h.ev_.set_network(net_);
      h.ev_.set_hybrid(search_.ev_.hybrid());
      h.tt = search_.tt.share();
      h.stop = false;
    }
  }
  thread_ = std::thread([this, pos, hist, lim, smp] {
    std::vector<std::thread> workers;
    if (smp) {
      Limits hl;
      hl.infinite = true;
      hl.depth = lim.depth;
      for (int i = 0; i < threads_ - 1; ++i)
        workers.emplace_back([this, i, pos, hist, hl] { helpers_[std::size_t(i)]->run(pos, hist, hl, {}, false); });
    }
    if (smp) send("info string smp workers " + std::to_string(workers.size() + 1));  // actual number of search threads of this search (main + helpers)
    SearchResult r = search_.run(pos, hist, lim, [this](const std::string& s) { send(s); }, true);
    for (auto& h : helpers_) h->stop = true;  // main finished (time, depth, stop): every helper aborts at its next check
    for (auto& w : workers) w.join();
    if (search_.params.lmr_diag) {
      for (std::size_t i = 0; i < r.lmr_diag.size(); ++i) {
        const auto& d = r.lmr_diag[i];
        if (!d.reduced) continue;
        send("info string lmr_diag depth_group " + std::to_string(i / 4) +
             " move_group " + std::to_string(i % 4) +
             " reduced " + std::to_string(d.reduced) +
             " initial_reduction_plies " + std::to_string(d.initial_reduction_plies) +
             " final_reduction_plies " + std::to_string(d.final_reduction_plies) +
             " fail_high " + std::to_string(d.fail_high) +
             " researches " + std::to_string(d.researches) +
             " confirmed " + std::to_string(d.confirmed_fail_high) +
             " pv " + std::to_string(d.pv) +
             " cut " + std::to_string(d.cut) +
             " improving " + std::to_string(d.improving) +
             " hist_pos " + std::to_string(d.history_positive) +
             " hist_neg " + std::to_string(d.history_negative));
      }
    }
    // UCI: in infinite/ponder mode bestmove may only be sent after stop (or ponderhit).
    while (!search_.stop && (lim.infinite || search_.pondering))
      std::this_thread::sleep_for(std::chrono::milliseconds(1));
    if (r.best == Move()) { send("bestmove 0000"); return; }
    std::string s = "bestmove " + r.best.str();
    if (!(r.ponder == Move())) s += " ponder " + r.ponder.str();
    send(s);
  });
}

std::uint64_t bench(std::ostream& out, int depth, std::shared_ptr<const nnue::Network> net, const SearchParams* params) {
  static const char* FENS[] = {
      Position::START_FEN,
      "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
      "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
      "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
      "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
      "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
      "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3",
      "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1",
  };
  std::uint64_t total = 0;
  auto t0 = std::chrono::steady_clock::now();
  for (const char* f : FENS) {
    Position p;
    p.set_fen(f);
    Search s;
    if (params) { s.params = *params; s.apply_params(); }
    s.ev_.set_network(net);
    Limits lim;
    lim.depth = depth;
    SearchResult r = s.run(p, {}, lim);
    out << f << " -> bestmove " << r.best.str() << " score " << format_score(r.score) << " nodes " << r.nodes << '\n';
    total += r.nodes;
  }
  auto ms = std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - t0).count();
  out << "Nodes searched: " << total << "\nTime (ms): " << ms << "\nNPS: " << (ms ? total * 1000 / ms : 0) << '\n';
  return total;
}
}  // namespace bt
