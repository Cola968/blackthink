// Self-play training data straight into BTDATA records (32 bytes, tools/nnue_pack.py). Split by game; positions in the exclusion list (all protected
// holdouts, 25-byte network keys in hex) are never written. A restarted run uses a new seed and new files.
// usage: bt_gen <net> <exclude.hex> <out dir> <nodes> <threads> <million positions>      production, one file pair per opening type
//        bt_gen <net> <exclude.hex> <out dir> <nodes> <threads> study <samples>          label study: samples re-searched with a cleared engine
// Opening types: r = 8-9 uniformly random plies; s = 12-20 plies, each the best of four random moves (sane but varied structures);
// e = synthetic endgames with near-equal material. Kept: quiet, not in check, |score| < 4000; decided positions, dead draws and bare endings are thinned out.
// games-<tag>.txt holds every 200th game (type|start fen|moves|result|reason|records) for an independent replay.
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
using Rng = std::mt19937_64;
static Rec pack(const Position& p, int score, std::uint32_t game) {
  Rec r{};
  r.occ = p.occupied(); r.score = std::int16_t(score); r.stm = std::uint8_t(p.side); r.game = game;
  int k = 0;
  for (U64 b = r.occ; b; b &= b - 1, ++k) r.nib[k / 2] |= std::uint8_t(p.piece_on(__builtin_ctzll(b)) << (4 * (k % 2)));
  return r;
}
static std::string key25(const Rec& x) {
  std::string k(reinterpret_cast<const char*>(&x), 24);
  k.push_back(char(x.stm));
  return k;
}
static int probe(Search& s, const Position& p, const std::vector<U64>& hist, std::uint64_t nodes) {
  Limits l; l.nodes = nodes; s.stop = false;
  return s.run(p, hist, l).score;
}
static bool random_opening(Position& p, std::vector<U64>& hist, Rng& rng) {
  for (int n = 8 + int(rng() & 1); n--;) {
    MoveList l; generate_legal(p, l);
    if (!l.n) return false;
    hist.push_back(p.key()); Undo u; p.make(l.m[rng() % std::uint64_t(l.n)], u);
  }
  return true;
}
static bool sane_opening(Position& p, std::vector<U64>& hist, Rng& rng, Search& s) {
  for (int n = 12 + int(rng() % 9); n--;) {
    MoveList l; generate_legal(p, l);
    if (!l.n) return false;
    Move best = l.m[0]; int bs = -VALUE_INF;
    hist.push_back(p.key());
    for (int t = 0; t < 4; ++t) {
      const Move m = l.m[rng() % std::uint64_t(l.n)];
      Undo u; p.make(m, u);
      MoveList r; generate_legal(p, r);
      const int v = r.n ? -probe(s, p, hist, 150) : p.in_check() ? VALUE_MATE : 0;
      p.unmake(m, u);
      if (v > bs) { bs = v; best = m; }
    }
    Undo u; p.make(best, u);
  }
  return true;
}
static bool endgame(Position& p, Rng& rng) {
  static const char* sets[] = {"", "r", "rr", "b", "n", "rb", "rn", "q", "bn", "bb", "qr", "rrn", "rrb"};
  static const char* odd[][2] = {{"r", "bn"}, {"r", "bb"}, {"b", "n"}, {"rb", "rn"}, {"bb", "bn"}, {"q", "rr"}, {"q", "rb"}, {"r", "n"}, {"r", "b"}, {"n", ""}, {"b", ""}, {"rr", "rbn"}, {"nn", "bb"}};
  char b[64]; std::memset(b, 0, 64);
  std::string a[2];
  if (rng() % 10 < 6) a[0] = a[1] = sets[rng() % 13];
  else { const auto& o = odd[rng() % 13]; const int f = int(rng() & 1); a[f] = o[0]; a[!f] = o[1]; }
  auto place = [&](char c, int lo, int hi) { for (int i = 0; i < 200; ++i) { const int q = lo + int(rng() % std::uint64_t(hi - lo)); if (!b[q]) { b[q] = c; return; } } };
  const int pawns = 1 + int(rng() % 7);
  for (int c = 0; c < 2; ++c) {
    const int np = std::max(0, pawns + (rng() % 4 == 0 ? (rng() & 1 ? 1 : -1) : 0));
    unsigned used = 0;
    for (int i = 0; i < np && i < 8; ++i) {
      int f = int(rng() % 8);
      if (rng() % 8) for (int t = 0; t < 8 && (used >> f & 1); ++t) f = int(rng() % 8);  // doubled pawns stay rare
      used |= 1u << f;
      const int r = 1 + std::min(int(rng() % 6), int(rng() % 6)), q = (c ? 7 - r : r) * 8 + f;
      if (!b[q]) b[q] = c ? 'p' : 'P';
    }
    place(c ? 'k' : 'K', c ? 24 : 0, c ? 64 : 40);
    for (char x : a[c]) place(c ? x : char(x - 32), 0, 64);
  }
  std::string f;
  for (int r = 7; r >= 0; --r) {
    int e = 0;
    for (int c = 0; c < 8; ++c) { const char x = b[r * 8 + c]; if (!x) { ++e; continue; } if (e) f += char('0' + e); e = 0; f += x; }
    if (e) f += char('0' + e);
    if (r) f += '/';
  }
  const bool white = rng() & 1;
  Position q;
  if (!q.set_fen(f + (white ? " b - - 0 40" : " w - - 0 40")) || q.in_check()) return false;  // the side that is not to move must not be in check
  return p.set_fen(f + (white ? " w - - 0 40" : " b - - 0 40"));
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
  const std::uint64_t nodes = std::strtoull(argv[4], nullptr, 10);
  const int threads = std::atoi(argv[5]);
  const bool study = !std::strcmp(argv[6], "study");
  const std::uint64_t goal = study ? std::strtoull(argv[7], nullptr, 10) : std::uint64_t(std::atof(argv[6]) * 1e6);
  const std::uint64_t seed = std::uint64_t(std::chrono::system_clock::now().time_since_epoch().count());
  const std::string tag = std::to_string(seed / 10000000 % 100000000);
  static const char TYPE[] = "rse";
  std::FILE *out[3][2] = {}, *log = std::fopen((dir + (study ? "/study-" : "/games-") + tag + ".txt").c_str(), "w");
  if (excluded.empty() || !log) return 1;
  if (!study)
    for (int t = 0; t < 3; ++t)
      for (int v = 0; v < 2; ++v)
        if (!(out[t][v] = std::fopen((dir + (v ? "/val-" : "/train-") + TYPE[t] + "-n" + argv[4] + "-" + tag + ".btd").c_str(), "wb"))) return 1;
  std::printf("seed %llu, %zu excluded keys, %llu nodes, %d threads\n", (unsigned long long)seed, excluded.size(), (unsigned long long)nodes, threads); std::fflush(stdout);
  std::mutex mx;
  std::uint64_t written = 0, blocked = 0, dup = 0, games = 0, wdl[3] = {0, 0, 0}, last = 0, per[3] = {0, 0, 0};
  std::vector<std::atomic<U64>> seen(study ? 1 : std::size_t(1) << 26);  // 2^32 bits; a chance collision costs at most about 1 % of the positions
  std::atomic<std::uint32_t> next{0};
  const auto t0 = std::chrono::steady_clock::now();
  auto work = [&](int id) {
    Rng rng(seed * 1000003 + std::uint64_t(id));
    Search s(8), small(1), deep(study ? 64 : 1);
    s.ev_.set_network(net); small.ev_.set_network(net); deep.ev_.set_network(net);
    std::vector<Rec> rec;
    while (true) {
      { std::lock_guard lk(mx); if (written >= goal) return; }
      Position p;
      std::vector<U64> hist;
      const unsigned x100 = unsigned(rng() % 100);
      const int type = x100 < 45 ? 0 : x100 < 88 ? 1 : 2;
      if (type) small.clear();
      if (!(type == 0 ? random_opening(p, hist, rng) : type == 1 ? sane_opening(p, hist, rng, small) : endgame(p, rng))) continue;
      const std::uint32_t game = next++;
      s.clear();
      rec.clear();
      std::string moves, lines; const std::string start = p.fen(); const char* why = "length";
      int result = 1, win[2] = {0, 0}, dead = 0;  // white's result 0..2
      std::uint64_t skip = 0, twice = 0;
      bool ok = true;
      for (int ply = 0; ply < 400; ++ply) {
        MoveList l; generate_legal(p, l);
        if (!l.n) { why = "stalemate"; if (p.in_check()) { why = "mate"; result = p.side == WHITE ? 0 : 2; } break; }
        if (p.halfmove >= 100 || p.insufficient_material()) { why = p.halfmove >= 100 ? "fifty" : "material"; break; }
        int rep = 0;
        for (int i = 2; i <= p.halfmove && i <= int(hist.size()); i += 2) rep += hist[hist.size() - std::size_t(i)] == p.key();
        if (rep >= 2) { why = "repetition"; break; }
        Limits lim; lim.nodes = nodes;
        s.stop = false;
        const SearchResult r = s.run(p, hist, lim);
        if (ply == 0 && std::abs(r.score) > 300) { ok = false; break; }
        const int white = p.side == WHITE ? r.score : -r.score, a = std::abs(r.score);
        if (!p.in_check() && !r.best.is_capture() && !r.best.is_promo() && a < 4000 && p.halfmove < 80 && dead < 4 && (a <= 1000 || rng() % 8 == 0) && (__builtin_popcountll(p.occupied()) >= 9 || rng() & 1)) {
          const Rec x = pack(p, r.score, game);
          const std::string k = key25(x);
          if (excluded.count(k)) ++skip;
          else if (study) {
            if (rng() % 25 == 0) {
              char t[256]; std::snprintf(t, sizeof t, "%c|%s|%d", TYPE[type], p.fen().c_str(), r.score); lines += t;
              deep.ev_.reset(p); lines += "|" + std::to_string(deep.ev_.evaluate(p));
              for (std::uint64_t n : {100, 1000, 2500, 5000, 10000, 40000, 200000}) {
                deep.clear(); deep.stop = false; Limits d; d.nodes = n;
                const SearchResult q = deep.run(p, hist, d);
                lines += "|" + std::to_string(q.score); if (n == 200000) lines += q.best.is_capture() || q.best.is_promo() ? "|t" : "|q";
              }
              rec.push_back(x); lines += "\n";
            }
          } else {
            const U64 h = std::hash<std::string>{}(k), bit = U64(1) << (h >> 32 & 63);
            if (seen[h & (seen.size() - 1)].fetch_or(bit) & bit) ++twice; else rec.push_back(x);
          }
        }
        win[0] = white >= 1000 ? win[0] + 1 : 0;
        win[1] = white <= -1000 ? win[1] + 1 : 0;
        dead = ply >= 40 && std::abs(white) < 10 && __builtin_popcountll(p.occupied()) < 16 ? dead + 1 : 0;
        if (win[0] >= 4) { result = 2; why = "adjudicated-win"; break; }
        if (win[1] >= 4) { result = 0; why = "adjudicated-win"; break; }
        if (dead >= 10) { why = "adjudicated-draw"; break; }
        if (game % 200 == 0 && !study) moves += r.best.str() + " ";
        hist.push_back(p.key()); Undo u; p.make(r.best, u);
      }
      if (!ok) continue;
      for (Rec& r : rec) r.wdl = std::uint8_t(r.stm == 0 ? result : 2 - result);
      std::lock_guard lk(mx);
      if (study) std::fputs(lines.c_str(), log);
      else {
        std::fwrite(rec.data(), 32, rec.size(), out[type][game % 100 == 7]);
        if (game % 200 == 0) {
          std::fprintf(log, "%c|%s|%s|%d|%s|", TYPE[type], start.c_str(), moves.c_str(), result, why);
          for (const Rec& r : rec) std::fprintf(log, "%016llx:%d:%d:%d ", (unsigned long long)r.occ, r.stm, r.score, r.wdl);
          std::fputc('\n', log);
        }
      }
      written += rec.size(); per[type] += rec.size(); blocked += skip; dup += twice; ++games; ++wdl[result];
      if (written - last >= 500000) {
        last = written;
        for (auto& o : out) for (auto* f : o) if (f) std::fflush(f);
        std::fflush(log);
        const double h = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count() / 3600;
        std::printf("%.1f M positions (r %.1f s %.1f e %.1f), %llu games (white %llu draw %llu black %llu), %llu excluded, %llu duplicates, %.2f M/h\n", double(written) / 1e6, double(per[0]) / 1e6,
                    double(per[1]) / 1e6, double(per[2]) / 1e6, (unsigned long long)games, (unsigned long long)wdl[2], (unsigned long long)wdl[1], (unsigned long long)wdl[0], (unsigned long long)blocked,
                    (unsigned long long)dup, double(written) / 1e6 / h);
        std::fflush(stdout);
      }
    }
  };
  std::vector<std::thread> t;
  for (int i = 0; i < threads; ++i) t.emplace_back(work, i);
  for (auto& x : t) x.join();
  for (auto& o : out) for (auto* f : o) if (f) std::fclose(f);
  std::fclose(log);
  std::printf("finished: %llu positions (r %llu s %llu e %llu), %llu games (white %llu draw %llu black %llu), %llu excluded, %llu duplicates\n", (unsigned long long)written, (unsigned long long)per[0],
              (unsigned long long)per[1], (unsigned long long)per[2], (unsigned long long)games, (unsigned long long)wdl[2], (unsigned long long)wdl[1], (unsigned long long)wdl[0], (unsigned long long)blocked, (unsigned long long)dup);
}
