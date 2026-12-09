#include "uci.hpp"
#include <algorithm>
#include <chrono>
#include <iostream>
#include <sstream>
#include <array>
#include "eval.hpp"
#include "see.hpp"
#include "syzygy.hpp"

namespace bt {
namespace {
struct Tunable { const char* name; int SearchParams::*field; int def, lo, hi; };
const std::vector<Tunable>& tunables() {
  static const std::vector<Tunable> t = {
      {"RFPMargin", &SearchParams::rfp_margin, 80, 0, 400},     {"RFPDepth", &SearchParams::rfp_max_depth, 6, 0, 12},
      {"NMPBase", &SearchParams::nmp_base, 3, 1, 8},             {"NMPDiv", &SearchParams::nmp_div, 6, 1, 32},
      {"NMPMinDepth", &SearchParams::nmp_min_depth, 3, 2, 12},   {"LMRBase", &SearchParams::lmr_base, 75, 0, 300},
      {"LMRDiv", &SearchParams::lmr_div, 225, 50, 600},          {"AspDelta", &SearchParams::asp_delta, 25, 5, 200},
      {"HistGravity", &SearchParams::hist_gravity, 0, 0, 1},     {"ContHist", &SearchParams::cont_hist, 0, 0, 1},
      {"LmrHist", &SearchParams::lmr_hist, 0, 0, 1},             {"CorrHist", &SearchParams::corr_hist, 0, 0, 1},
      {"LmrAdapt", &SearchParams::lmr_adapt, 0, 0, 1},
      {"TTPrefetch", &SearchParams::tt_prefetch, 0, 0, 1},
      {"SMPDiversity", &SearchParams::smp_diversity, 0, 0, 1}};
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
    send("option name Clear Hash type button");
    send("option name Threads type spin default 1 min 1 max 16");
    send("option name TTAtomic type spin default 0 min 0 max 1");
    send("option name RootVote type spin default 0 min 0 max 1");
    send("option name Move Overhead type spin default 30 min 0 max 5000");
    send("option name Ponder type check default false");
    send("option name EvalFile type string default <empty>");
    send("option name SyzygyPath type string default <empty>");
    // Experiment options (docs/V0.5/STRENGTH-PLAN.md); the defaults are the V0.4 behaviour.
    send("option name EvalMode type combo default nnue var nnue var hybrid");
    for (const auto& o : tunables())
      send(std::string("option name ") + o.name + " type spin default " + std::to_string(o.def) + " min " + std::to_string(o.lo) + " max " +
           std::to_string(o.hi));
    send("uciok");
  } else if (tok == "isready") {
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
    bench(o, d);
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
  if (name == "SyzygyPath") {
    syzygy_path_.clear();
    if (!value.empty() && value != "<empty>") {
      if (syzygy_configure(value)) { syzygy_path_ = value; send("info string SyzygyPath loaded"); }
      else send("info string SyzygyPath unavailable; using normal search");
    }
  } else if (name == "Move Overhead") {
    try { move_overhead_ = std::clamp(std::stoi(value), 0, 5000); } catch (...) {}
  } else if (name == "TTAtomic") {
    try { search_.tt.set_atomic_mode(std::stoi(value) != 0); }
    catch (...) { send("info string TTAtomic switch failed"); }
  } else if (name == "RootVote") {
    try { root_vote_ = std::stoi(value) != 0; } catch (...) {}
  } else if (name == "Threads") {
    try {
      int n = std::clamp(std::stoi(value), 1, 16);
      std::vector<std::unique_ptr<Search>> next;
      for (int i = 1; i < n; ++i) next.push_back(std::make_unique<Search>(1));
      helpers_ = std::move(next);
      threads_ = n;
    } catch (...) { send("info string Threads allocation failed; previous setting retained"); }
  } else if (name == "Hash") {
    try {
      search_.tt.resize(std::size_t(std::clamp(std::stoll(value), 1LL, (long long)TranspositionTable::MAX_MB)));
    } catch (const std::bad_alloc&) {
      search_.tt.resize(TranspositionTable::DEFAULT_MB);
      send("info string Hash allocation failed, using default size");
    } catch (...) {}
  } else if (name == "Clear Hash") {
    search_.tt.clear();
  } else if (name == "EvalMode") {
    if (value == "nnue" || value == "hybrid") search_.ev_.set_hybrid(value == "hybrid");
    else send("info string EvalMode: unknown value " + value);
  } else if (const Tunable* t = find_tunable(name)) {
    try {
      search_.params.*(t->field) = std::clamp(std::stoi(value), t->lo, t->hi);
      search_.apply_params();
    } catch (...) {}
  } else if (name == "EvalFile") {
    // Empty (or "<empty>") selects the classical evaluation. A file that fails validation is rejected and the
    // engine stays on the classical evaluation: never a crash, never a half-loaded network.
    net_.reset();
    if (!value.empty() && value != "<empty>") {
      std::string err;
      net_ = nnue::load_file(value, err);
      if (!net_) send("info string EvalFile rejected, using classical evaluation: " + err);
      else send("info string EvalFile loaded: hidden " + std::to_string(net_->hidden));
    }
    search_.ev_.set_network(net_);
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
  search_.pondering = lim.ponder;
  Position pos = pos_;
  std::vector<U64> hist = history_;
  thread_ = std::thread([this, pos, hist, lim] {
    SearchResult r;
    if (!syzygy_path_.empty() && !lim.mate && !lim.infinite && !lim.ponder && lim.searchmoves.empty()) {
      r.best = syzygy_root(pos, hist, syzygy_path_, r.score);
      if (r.best != Move()) {
        send("info depth 1 score cp " + std::to_string(r.score) + " nodes 0 time 0 tbhits 1 pv " + r.best.str());
      }
    }
    if (r.best == Move()) r = parallel_run(pos, hist, lim);
    // UCI: in infinite/ponder mode bestmove may only be sent after stop (or ponderhit).
    while (!search_.stop && (lim.infinite || search_.pondering))
      std::this_thread::sleep_for(std::chrono::milliseconds(1));
    if (r.best == Move()) { send("bestmove 0000"); return; }
    std::string s = "bestmove " + r.best.str();
    if (!(r.ponder == Move())) s += " ponder " + r.ponder.str();
    send(s);
  });
}

SearchResult Uci::parallel_run(const Position& pos, const std::vector<U64>& hist, const Limits& lim) {
  auto report = [this](const std::string& s) { send(s); };
  // Preserve reproducible fixed-node and fixed-depth teacher/benchmark behavior.
  // Ponder uses the established single-thread clock lifecycle.
  if (lim.nodes || lim.depth != MAX_PLY - 1 || lim.mate || lim.ponder)
    return search_.run(pos, hist, lim, report);
  auto began = std::chrono::steady_clock::now();
  auto final_info = [&](const SearchResult& r) {
    auto ms = std::max<std::int64_t>(1, std::chrono::duration_cast<std::chrono::milliseconds>(
        std::chrono::steady_clock::now() - began).count());
    if (r.depth > 0) {
      std::string line = "info depth " + std::to_string(r.depth) + " score " + format_score(r.score) +
        " nodes " + std::to_string(r.nodes) + " nps " + std::to_string(r.nodes * 1000 / ms) +
        " hashfull " + std::to_string(search_.tt.hashfull()) +
        " time " + std::to_string(ms) + " pv";
      for (auto m : r.pv) line += " " + m.str();
      report(line);
    }
  };
  if (threads_ == 1) {
    SearchResult r = search_.run(pos, hist, lim, report);
    final_info(r);
    return r;
  }
  std::atomic<bool> cancel{false};
  std::vector<SearchResult> results(helpers_.size());
  std::vector<std::thread> pool;
  pool.reserve(helpers_.size());
  search_.tt.set_shared(true);
  search_.tt.new_search();
  search_.configure_parallel(&search_.tt, 0);
  // Worker-local board, NNUE accumulators, history and PV. Only immutable network and locked TT are shared.
  for (std::size_t i = 0; i < helpers_.size(); ++i) {
    auto& h = *helpers_[i];
    h.params = search_.params;
    h.apply_params();
    if (h.ev_.network() != net_.get()) h.ev_.set_network(net_);
    h.ev_.set_hybrid(search_.ev_.hybrid());
    h.stop = false;
    h.configure_parallel(&search_.tt, int(i + 1), &cancel);
  }
  Limits worker_lim = lim;
  worker_lim.movetime = -1;
  worker_lim.time[0] = worker_lim.time[1] = -1;
  worker_lim.infinite = true;
  try {
    for (std::size_t i = 0; i < helpers_.size(); ++i)
      pool.emplace_back([&, i] { results[i] = helpers_[i]->run(pos, hist, worker_lim); });
  } catch (const std::system_error&) {
    report("info string worker launch partially failed; continuing with available workers");
  }
  SearchResult main = search_.run(pos, hist, lim, report);
  cancel.store(true, std::memory_order_relaxed);
  for (auto& t : pool) t.join();
  std::uint64_t total = main.nodes;
  const int main_depth = main.depth;
  int selected = 0;
  for (auto& r : results) total += r.nodes;
  // Voting only among completed, legal, near-deepest root results. A proven
  // main mate stays authoritative; a helper mating win outranks non-mates.
  if (root_vote_ && std::abs(main.score) < VALUE_MATE_BOUND) {
    std::vector<const SearchResult*> choices{&main};
    for (auto& r : results) choices.push_back(&r);
    auto valid = [](const SearchResult& r) {
      return r.depth > 0 && !r.pv.empty() && r.pv.front() == r.best && !(r.best == Move());
    };
    int max_d = main.depth, min_score = VALUE_INF;
    int mate_pick = -1;
    for (std::size_t i = 0; i < choices.size(); ++i) {
      const auto& r = *choices[i];
      if (!valid(r)) continue;
      max_d = std::max(max_d, r.depth);
      if (r.score >= VALUE_MATE_BOUND &&
          (mate_pick < 0 || r.score > choices[mate_pick]->score)) mate_pick = int(i);
    }
    if (mate_pick >= 0) selected = mate_pick;
    else {
      auto eligible = [&](const SearchResult& r) {
        return valid(r) && r.depth >= max_d - 2 && r.score > -VALUE_MATE_BOUND;
      };
      for (auto r : choices) if (eligible(*r)) min_score = std::min(min_score, r->score);
      std::vector<std::pair<Move, std::int64_t>> votes;
      for (auto r : choices) if (eligible(*r)) {
        const auto weight = std::int64_t(std::clamp(r->score - min_score + 20, 20, 200)) * (r->depth + 1);
        auto it = std::find_if(votes.begin(), votes.end(), [&](const auto& v) { return v.first == r->best; });
        if (it == votes.end()) votes.emplace_back(r->best, weight);
        else it->second += weight;
      }
      if (!votes.empty()) {
        auto winner = std::max_element(votes.begin(), votes.end(), [](const auto& a, const auto& b) { return a.second < b.second; })->first;
        int idx = -1;
        for (std::size_t i = 0; i < choices.size(); ++i) {
          const auto& r = *choices[i];
          if (eligible(r) && r.best == winner && (idx < 0 || r.depth > choices[idx]->depth ||
              (r.depth == choices[idx]->depth && r.score > choices[idx]->score))) idx = int(i);
        }
        if (idx >= 0) selected = idx;
      }
    }
    if (selected) main = results[selected-1];
  } else {
    for (std::size_t i = 0; i < results.size(); ++i) {
      auto& r = results[i];
      if (std::abs(main.score) < VALUE_MATE_BOUND && r.depth > main.depth && !r.pv.empty()) {
        main = r; selected = int(i + 1);
      }
    }
  }
  for (auto& h : helpers_) h->configure_parallel(nullptr, 0);
  search_.configure_parallel(nullptr, 0);
  search_.tt.set_shared(false);
  main.nodes = total;
  report("info string SMP threads " + std::to_string(pool.size() + 1) +
         " main_depth " + std::to_string(main_depth) + " chosen_worker " + std::to_string(selected));
  final_info(main);
  return main;
}

std::uint64_t bench(std::ostream& out, int depth, std::shared_ptr<const nnue::Network> net) {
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

