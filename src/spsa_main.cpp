// In-process SPSA tuner for the search constants: every iteration plays one colour-swapped pair of theta+c*delta against theta-c*delta.
// usage: bt_spsa <net> <book.epd> <state file> <iterations> <threads> <base ms> <inc ms> [only=Name,Name,...] [skip=Name,...]
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <map>
#include <mutex>
#include <random>
#include <sstream>
#include <thread>
#include "search.hpp"
using namespace bt;
struct P { const char* name; int SearchParams::*f; double def, lo, hi, theta, c; bool on; };
static std::vector<P> params() {
  std::vector<P> v = {
#define X(n, d, lo, hi) {#n, &SearchParams::n, double(d), double(lo), double(hi), double(d), std::max((hi - lo) / 20.0, 0.5), true},
      BT_SEARCH_PARAMS(X)
#undef X
  };
  return v;
}
static double play(Search& w, Search& b, const std::string& fen, int base, int inc) {  // white's result
  Position p;
  if (!p.set_fen(fen)) return 0.5;
  w.clear(); b.clear();
  std::vector<U64> hist;
  double clock[2] = {double(base), double(base)};
  int win[2] = {0, 0}, dead = 0;
  for (int ply = 0; ply < 400; ++ply) {
    MoveList l;
    generate_legal(p, l);
    if (!l.n) return p.in_check() ? (p.side == WHITE ? 0.0 : 1.0) : 0.5;
    if (p.halfmove >= 100 || p.insufficient_material()) return 0.5;
    int rep = 0;
    for (int i = 2; i <= p.halfmove && i <= int(hist.size()); i += 2) rep += hist[hist.size() - std::size_t(i)] == p.key();
    if (rep >= 2) return 0.5;
    Search& s = p.side == WHITE ? w : b;
    Limits lim;
    lim.move_overhead = 2;
    lim.time[p.side] = std::max(1, int(clock[p.side]));
    lim.inc[p.side] = inc;
    const auto t0 = std::chrono::steady_clock::now();
    s.stop = false;  // a search that ended on its limit leaves the flag set
    const SearchResult r = s.run(p, hist, lim);
    const double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
    if (ms > clock[p.side] + 60) return p.side == WHITE ? 0.0 : 1.0;
    clock[p.side] = std::max(1.0, clock[p.side] - ms) + inc;
    const int white = p.side == WHITE ? r.score : -r.score;
    win[0] = white >= 600 ? win[0] + 1 : 0;
    win[1] = white <= -600 ? win[1] + 1 : 0;
    dead = ply >= 60 && std::abs(white) < 8 ? dead + 1 : 0;
    if (win[0] >= 6) return 1.0;
    if (win[1] >= 6) return 0.0;
    if (dead >= 12) return 0.5;
    hist.push_back(p.key());
    Undo u;
    p.make(r.best, u);
  }
  return 0.5;
}
int main(int argc, char** argv) {
  if (argc < 8) return 2;
  std::string err;
  auto net = nnue::load_file(argv[1], err);
  if (!net) { std::puts(err.c_str()); return 1; }
  const std::string state = argv[3];
  const int N = std::atoi(argv[4]), threads = std::atoi(argv[5]), base = std::atoi(argv[6]), inc = std::atoi(argv[7]);
  auto ps = params();
  for (int i = 8; i < argc; ++i) {
    const std::string a = argv[i];
    const std::string list = "," + a.substr(5) + ",";
    for (auto& p : ps) {
      const bool in = list.find("," + std::string(p.name) + ",") != std::string::npos;
      if (a.rfind("only=", 0) == 0) p.on = in; else if (in) p.on = false;
    }
  }
  std::vector<std::string> book;
  {  // every 13th line of the first part of the book
    std::ifstream f(argv[2]); std::string l;
    for (long n = 0; book.size() < 100000 && std::getline(f, l); ++n) if (n % 13 == 5) book.push_back(l);
  }
  int done = 0, first = 0;
  double sum = 0;
  { std::ifstream f(state); std::string k; double v; while (f >> k >> v) { if (k == "#iterations") done = int(v); for (auto& p : ps) if (k == p.name) p.theta = v; } }
  first = done;
  std::printf("start at iteration %d of %d, %zu openings\n", done, N, book.size()); std::fflush(stdout);
  std::mutex mx;
  const auto begin = std::chrono::steady_clock::now();
  const double A = 0.1 * N, alpha = 0.602, gamma = 0.101, r_end = 0.002;
  auto save = [&] {
    { std::ofstream o(state + ".tmp"); o << "#iterations " << done << '\n'; for (auto& p : ps) o << p.name << ' ' << p.theta << '\n'; }
    std::remove(state.c_str()); std::rename((state + ".tmp").c_str(), state.c_str());
  };
  auto work = [&](int id) {
    std::mt19937_64 rng(std::random_device{}() + std::uint64_t(id) * 7919);
    Search a(16), b(16);
    a.ev_.set_network(net); b.ev_.set_network(net);
    while (true) {
      std::vector<double> d(ps.size(), 0), step(ps.size(), 0);
      std::string fen;
      {
        std::lock_guard lk(mx);
        if (done >= N) return;
        const double k = done + 1;
        for (std::size_t i = 0; i < ps.size(); ++i) {
          P& p = ps[i];
          if (!p.on) { a.params.*p.f = b.params.*p.f = int(std::lround(p.theta)); continue; }
          const double ck = p.c * std::pow(double(N), gamma) / std::pow(k, gamma), ak = r_end * p.c * p.c * std::pow(A + N, alpha) / std::pow(A + k, alpha);
          d[i] = (rng() & 1) ? 1 : -1;
          step[i] = ak / ck;
          const double u = double(rng() >> 11) / 9007199254740992.0;
          auto val = [&](double x) { return int(std::floor(std::clamp(x, p.lo, p.hi) + u)); };
          a.params.*p.f = std::clamp(val(p.theta + ck * d[i]), int(p.lo), int(p.hi));
          b.params.*p.f = std::clamp(val(p.theta - ck * d[i]), int(p.lo), int(p.hi));
        }
        fen = book[rng() % book.size()];
      }
      a.apply_params(); b.apply_params();
      const double r = play(a, b, fen, base, inc) + (1.0 - play(b, a, fen, base, inc)) - 1.0;  // -1..1 for the plus side
      std::lock_guard lk(mx);
      ++done;
      sum += r;
      for (std::size_t i = 0; i < ps.size(); ++i)
        if (ps[i].on) ps[i].theta = std::clamp(ps[i].theta + step[i] * 2 * r * d[i], ps[i].lo, ps[i].hi);
      if (done % 50 == 0) save();
      if (done % 1000 == 0 || done == first + 100) {
        std::printf("iteration %d (%.0f pairs/h):", done, (done - first) * 3600.0 / std::chrono::duration<double>(std::chrono::steady_clock::now() - begin).count());
        for (auto& p : ps) if (p.on && std::abs(p.theta - p.def) > 0.4 * p.c) std::printf(" %s %.1f(%.0f)", p.name, p.theta, p.def);  // only clear moves
        std::puts(""); std::fflush(stdout);
      }
    }
  };
  std::vector<std::thread> t;
  for (int i = 0; i < threads; ++i) t.emplace_back(work, i);
  for (auto& x : t) x.join();
  save();
  std::puts("finished");
}
