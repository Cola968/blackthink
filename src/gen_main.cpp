// Self-play training data straight into BTDATA records (32 bytes, tools/nnue_pack.py). Split by game; positions in the exclusion list (all protected
// holdouts, 25-byte network keys in hex) are never written. A restarted run uses a new seed and new files.
// usage: bt_gen <net> <exclude.hex> <out dir> <nodes> <threads> <million positions>
#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <mutex>
#include <random>
#include <string>
#include <thread>
#include <unordered_set>
#include "search.hpp"
using namespace bt;
#pragma pack(push, 1)
struct Rec { U64 occ; std::uint8_t nib[16]; std::int16_t score; std::uint8_t wdl, stm; std::uint32_t game; };
#pragma pack(pop)
static_assert(sizeof(Rec) == 32);
static Rec pack(const Position& p, int score, std::uint32_t game) {
  Rec r{};
  r.occ = p.occupied(); r.score = std::int16_t(score); r.stm = std::uint8_t(p.side); r.game = game;
  int k = 0;
  for (U64 b = r.occ; b; b &= b - 1, ++k) r.nib[k / 2] |= std::uint8_t(p.piece_on(__builtin_ctzll(b)) << (4 * (k % 2)));
  return r;
}
int main(int argc, char** argv) {
  if (argc < 7) return 2;
  std::string err;
  auto net = nnue::load_file(argv[1], err);
  if (!net) { std::puts(err.c_str()); return 1; }
  std::unordered_set<std::string> excluded;
  {
    std::ifstream f(argv[2]); std::string l;
    while (std::getline(f, l)) {
      while (!l.empty() && l.back() == '\r') l.pop_back();
      if (l.size() != 50) { std::printf("bad exclusion line %zu\n", l.size()); return 1; }
      std::string k(25, '\0');
      for (int i = 0; i < 25; ++i) k[std::size_t(i)] = char(std::stoi(l.substr(std::size_t(i) * 2, 2), nullptr, 16));
      excluded.insert(k);
    }
  }
  const std::string dir = argv[3];
  const std::uint64_t nodes = std::strtoull(argv[4], nullptr, 10), goal = std::uint64_t(std::atof(argv[6]) * 1e6);
  const int threads = std::atoi(argv[5]);
  const std::uint64_t seed = std::uint64_t(std::chrono::system_clock::now().time_since_epoch().count());
  const std::string tag = std::to_string(seed / 10000000 % 100000000);
  std::FILE* out[2] = {std::fopen((dir + "/train-" + tag + ".btd").c_str(), "wb"), std::fopen((dir + "/val-" + tag + ".btd").c_str(), "wb")};
  if (excluded.empty() || !out[0] || !out[1]) return 1;
  std::printf("seed %llu, %zu excluded keys, %llu nodes, %d threads\n", (unsigned long long)seed, excluded.size(), (unsigned long long)nodes, threads); std::fflush(stdout);
  std::mutex mx;
  std::uint64_t written = 0, blocked = 0, games = 0, wdl[3] = {0, 0, 0}, last = 0;
  std::atomic<std::uint32_t> next{0};
  const auto t0 = std::chrono::steady_clock::now();
  auto work = [&](int id) {
    std::mt19937_64 rng(seed * 1000003 + std::uint64_t(id));
    Search s(8);
    s.ev_.set_network(net);
    std::vector<Rec> rec;
    while (true) {
      { std::lock_guard lk(mx); if (written >= goal) return; }
      Position p;
      std::vector<U64> hist;
      bool ok = true;
      for (int n = 8 + int(rng() & 1); n--;) {
        MoveList l; generate_legal(p, l);
        if (!l.n) { ok = false; break; }
        hist.push_back(p.key()); Undo u; p.make(l.m[rng() % std::uint64_t(l.n)], u);
      }
      if (!ok) continue;
      const std::uint32_t game = next++;
      s.clear();
      rec.clear();
      int result = 1, win[2] = {0, 0}, dead = 0;  // white's result 0..2
      std::uint64_t skip = 0;
      for (int ply = 0; ply < 400; ++ply) {
        MoveList l; generate_legal(p, l);
        if (!l.n) { if (p.in_check()) result = p.side == WHITE ? 0 : 2; break; }
        if (p.halfmove >= 100 || p.insufficient_material()) break;
        int rep = 0;
        for (int i = 2; i <= p.halfmove && i <= int(hist.size()); i += 2) rep += hist[hist.size() - std::size_t(i)] == p.key();
        if (rep >= 2) break;
        Limits lim; lim.nodes = nodes;
        s.stop = false;
        const SearchResult r = s.run(p, hist, lim);
        if (ply == 0 && std::abs(r.score) > 500) { ok = false; break; }
        const int white = p.side == WHITE ? r.score : -r.score;
        if (!p.in_check() && !r.best.is_capture() && !r.best.is_promo() && std::abs(r.score) < 4000 && p.halfmove < 80) {
          const Rec x = pack(p, r.score, game);
          std::string k(reinterpret_cast<const char*>(&x), 24);
          k.push_back(char(x.stm));
          if (excluded.count(k)) ++skip; else rec.push_back(x);
        }
        win[0] = white >= 1500 ? win[0] + 1 : 0;
        win[1] = white <= -1500 ? win[1] + 1 : 0;
        dead = ply >= 80 && std::abs(white) < 6 ? dead + 1 : 0;
        if (win[0] >= 5) { result = 2; break; }
        if (win[1] >= 5) { result = 0; break; }
        if (dead >= 14) break;
        hist.push_back(p.key()); Undo u; p.make(r.best, u);
      }
      if (!ok) continue;
      for (Rec& r : rec) r.wdl = std::uint8_t(r.stm == 0 ? result : 2 - result);
      std::lock_guard lk(mx);
      std::fwrite(rec.data(), 32, rec.size(), out[game % 100 == 7]);
      written += rec.size(); blocked += skip; ++games; ++wdl[result];
      if (written - last >= 500000) {
        last = written;
        std::fflush(out[0]); std::fflush(out[1]);
        const double h = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count() / 3600;
        std::printf("%.1f M positions, %llu games (white %llu draw %llu black %llu), %llu excluded, %.2f M/h\n", double(written) / 1e6, (unsigned long long)games, (unsigned long long)wdl[2],
                    (unsigned long long)wdl[1], (unsigned long long)wdl[0], (unsigned long long)blocked, double(written) / 1e6 / h);
        std::fflush(stdout);
      }
    }
  };
  std::vector<std::thread> t;
  for (int i = 0; i < threads; ++i) t.emplace_back(work, i);
  for (auto& x : t) x.join();
  std::fclose(out[0]); std::fclose(out[1]);
  std::printf("finished: %llu positions\n", (unsigned long long)written);
}
