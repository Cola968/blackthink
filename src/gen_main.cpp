// Self-play training data straight into BTDATA records (32 bytes, tools/nnue_pack.py). Split by game; positions in the exclusion list (all protected
// holdouts, 25-byte network keys in hex) are never written. A restarted run uses a new seed and new files.
// usage: bt_gen <net> <exclude.hex> <out dir> <nodes> <threads> <million positions>      production, one file pair per opening type
//        bt_gen <net> <exclude.hex> <out dir> <nodes> <threads> study <samples>          label study: samples re-searched with a cleared engine
//        bt_gen <net> <exclude.hex> <out dir> <nodes> <threads> decided <million positions> <btd>...   decided positions, see decided()
// Opening types: r = 8-9 uniformly random plies; s = 12-20 plies, each the best of four random moves (sane but varied structures);
// e = synthetic endgames with near-equal material. Kept: quiet, not in check, |score| < 4000; decided positions, dead draws and bare endings are thinned out.
//   w = positions of own earlier games from chosen classes (GEN_STARTS=file.btd, GEN_WPCT=percent of the games), varied by two sane plies; castling rights are lost,
//       so the file must only hold positions where they do not matter (tools/op3600/weak_starts.py).
//   t = positions from inside the search of the game moves (GEN_TREE=chance in percent per move): uniformly drawn from all positions the net evaluated, then searched
//       on their own with the same budget, own cleared tables, fifty-move counter at zero; no game result, the wdl byte is not valid. Only quiet ones out of check are kept, like everywhere else.
// Moves (31.12.2026): next to every .btd of a production run lies a .bmv with one 8-byte Aux per row, same order; the .btd is unchanged, old programs ignore the .bmv.
//   pol-train-X / pol-val-X (.btd + .bmv): positions the value data leaves out because the side to move is in check or the best move is a capture or promotion. For learning
//   moves only; without them a policy would only ever see quiet moves. Not deduplicated here.
// GEN_FULL=percent of the r/s/e games that are played to the end by the rules, never adjudicated (flag 64 = drawn for this sample before the game).
//   Only the set of ALL games with flag 64 is an unbiased sample of results. Flag 16 = the game really ended in mate, stalemate or dead position (set after the game).
//   played = 0 also in the last position of an adjudicated game: its best move was never made.
// wdl 33 = draw by threefold repetition or fifty moves in the game: a draw by the rules if claimed.
// games-<tag>.txt holds every 200th game (type|start fen|moves|result|reason|records) for an independent replay.
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <memory>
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
constexpr std::uint8_t UNKNOWN = 255;  // wdl byte: 0 loss, 1 real draw, 2 win for the side to move; 16 17 18 the same but adjudicated; 255 no game result. Independent of score == 0
struct Aux { std::uint16_t best, played; std::uint8_t depth, flags, check, version; };  // moves: from | to << 6 | flags << 12 as in types.hpp; played 0 = the position was not in a game
static_assert(sizeof(Aux) == 8);
enum : std::uint8_t { F_CHECK = 1, F_CAPTURE = 2, F_PROMO = 4, F_STALE = 8, F_NATURAL = 16, F_TREE = 32, F_SAMPLE = 64 };
struct Row { Rec r; Aux a; };
using Rng = std::mt19937_64;
static Rec pack(const Position& p, int score, std::uint32_t game) {
  Rec r{};
  r.occ = p.occupied(); r.score = std::int16_t(score); r.stm = std::uint8_t(p.side); r.game = game;
  int k = 0;
  for (U64 b = r.occ; b; b &= b - 1, ++k) r.nib[k / 2] |= std::uint8_t(p.piece_on(__builtin_ctzll(b)) << (4 * (k % 2)));
  return r;
}
static Aux aux(const Rec& x, const SearchResult& r, bool in_check, Move played, bool full, bool inner) {
  std::uint8_t c = std::uint8_t(0x5A + x.stm);  // ties the row to its position
  for (int i = 0; i < 24; ++i) c = std::uint8_t(c * 31 + reinterpret_cast<const std::uint8_t*>(&x)[i]);
  return {r.best.v, played.v, std::uint8_t(std::min(r.depth, 255)), std::uint8_t((in_check ? F_CHECK : 0) | (r.best.is_capture() ? F_CAPTURE : 0) | (r.best.is_promo() ? F_PROMO : 0) | (r.stale ? F_STALE : 0) | (full ? F_SAMPLE : 0) | (inner ? F_TREE : 0)), c, 1};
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
static bool sane_plies(Position& p, std::vector<U64>& hist, Rng& rng, Search& s, int n);
static bool sane_opening(Position& p, std::vector<U64>& hist, Rng& rng, Search& s) { return sane_plies(p, hist, rng, s, 12 + int(rng() % 9)); }
static bool sane_plies(Position& p, std::vector<U64>& hist, Rng& rng, Search& s, int n) {
  while (n--) {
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
static bool unpack(Position& p, const Rec& x) {
  char b[64]; std::memset(b, 0, 64);
  int k = 0;
  for (U64 o = x.occ; o; o &= o - 1, ++k) b[__builtin_ctzll(o)] = "PNBRQKpnbrqk"[x.nib[k / 2] >> (4 * (k % 2)) & 15];
  std::string f;
  for (int r = 7; r >= 0; --r) {
    int e = 0;
    for (int c = 0; c < 8; ++c) { const char y = b[r * 8 + c]; if (!y) { ++e; continue; } if (e) f += char('0' + e); e = 0; f += y; }
    if (e) f += char('0' + e);
    if (r) f += '/';
  }
  return p.set_fen(f + (x.stm ? " b - - 0 20" : " w - - 0 20"));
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
// Positions the ordinary data does not contain: the side that is already behind in a stored position loses one or two more men (one in eight: only its
// king remains). The label is a fresh search with the given network, which must not saturate; mates and larger values are stored as +-3000.
static bool decided(Position& p, const Rec& x, Rng& rng) {
  char b[64]; std::memset(b, 0, 64);
  int k = 0, men[32], n = 0;
  const int loser = x.score > 0 ? !x.stm : x.stm;
  for (U64 o = x.occ; o; o &= o - 1, ++k) {
    const int q = __builtin_ctzll(o), v = x.nib[k / 2] >> (4 * (k % 2)) & 15;
    b[q] = "PNBRQKpnbrqk"[v];
    if (v / 6 == loser && v % 6 != KING) men[n++] = q;
  }
  if (!n) return false;
  const int drop = rng() % 8 ? 1 + int(rng() & 1) : n;
  for (int i = 0; i < drop && n; ++i) { const std::size_t j = rng() % std::uint64_t(n); b[men[j]] = 0; men[j] = men[--n]; }
  std::string f;
  for (int r = 7; r >= 0; --r) {
    int e = 0;
    for (int c = 0; c < 8; ++c) { const char y = b[r * 8 + c]; if (!y) { ++e; continue; } if (e) f += char('0' + e); e = 0; f += y; }
    if (e) f += char('0' + e);
    if (r) f += '/';
  }
  Position q;
  if (!q.set_fen(f + (x.stm ? " w - - 0 40" : " b - - 0 40")) || q.in_check()) return false;
  return p.set_fen(f + (x.stm ? " b - - 0 40" : " w - - 0 40")) && !p.in_check();
}
static int decided_main(std::shared_ptr<const nnue::Network> net, const std::unordered_set<std::string>& excluded, int argc, char** argv) {
  const std::string dir = argv[3], tag = std::to_string(std::chrono::system_clock::now().time_since_epoch().count() / 10000000 % 100000000);
  const std::uint64_t nodes = std::strtoull(argv[4], nullptr, 10), goal = std::uint64_t(std::atof(argv[7]) * 1e6);
  std::FILE* out[2];
  for (int v = 0; v < 2; ++v)
    if (!(out[v] = std::fopen((dir + (v ? "/val-d-n" : "/train-d-n") + argv[4] + "-" + tag + ".btd").c_str(), "wb"))) return 1;
  std::mutex mx; std::atomic<bool> done{false};
  std::uint64_t written = 0, blocked = 0, weak = 0, tactical = 0, capped = 0, hist[4] = {0, 0, 0, 0};
  auto work = [&](int id) {
    Rng rng(std::random_device{}() + std::uint64_t(id) * 7919);
    auto owner = std::make_unique<Search>(4); Search& s = *owner; s.ev_.set_network(net);
    std::ifstream f[16]; std::uint64_t rows[16]; const int nf = std::min(argc - 8, 16);
    for (int i = 0; i < nf; ++i) { f[i].open(argv[8 + i], std::ios::binary); f[i].seekg(0, std::ios::end); rows[i] = std::uint64_t(f[i].tellg()) / 32; }
    std::vector<Rec> in(4096), res;
    std::uint64_t b = 0, w = 0, t = 0, c = 0;
    while (!done) {
      const int i = int(rng() % std::uint64_t(nf));
      if (rows[i] <= in.size()) { std::lock_guard lk(mx); std::printf("source %d too small\n", i); done = true; return; }
      f[i].seekg(std::streamoff(rng() % (rows[i] - in.size()) * 32)); f[i].read(reinterpret_cast<char*>(in.data()), std::streamsize(in.size() * 32));
      for (const Rec& x : in) {
        if (std::abs(x.score) < 300 || rng() % 4) continue;
        Position p;
        if (!decided(p, x, rng)) continue;
        Limits l; l.nodes = nodes; s.stop = false; s.clear();
        const SearchResult r = s.run(p, {}, l);
        if (r.best == Move() || r.best.is_capture() || r.best.is_promo()) { ++t; continue; }
        if (std::abs(r.score) < 600) { ++w; continue; }
        c += std::abs(r.score) > 3000;
        const Rec y = pack(p, std::clamp(r.score, -3000, 3000), 0xC0000000u + std::uint32_t(rng() & 0x0FFFFFFF));
        if (excluded.count(key25(y))) { ++b; continue; }
        res.push_back(y); res.back().wdl = UNKNOWN;  // never played: the sign of the score is not a game result
      }
      if (res.size() < 2000) continue;
      std::lock_guard lk(mx);
      if (done) return;
      for (const Rec& y : res) { std::fwrite(&y, 32, 1, out[y.game % 20 == 0]); const int a = std::abs(y.score); ++hist[a < 1000 ? 0 : a < 1500 ? 1 : a < 3000 ? 2 : 3]; }
      written += res.size(); blocked += b; weak += w; tactical += t; capped += c; b = w = t = c = 0; res.clear();
      if (written >= goal) done = true;
    }
  };
  std::vector<std::thread> th;
  const auto t0 = std::chrono::steady_clock::now();
  for (int i = 0; i < std::atoi(argv[5]); ++i) th.emplace_back(work, i);
  for (auto& x : th) x.join();
  for (auto* o : out) std::fclose(o);
  std::printf("%llu decided positions in %.0f s; |score| <1000 %llu, <1500 %llu, <3000 %llu, 3000 %llu; dropped: excluded %llu, below 600 %llu, tactical %llu\n", (unsigned long long)written,
              std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count(), (unsigned long long)hist[0], (unsigned long long)hist[1], (unsigned long long)hist[2], (unsigned long long)hist[3],
              (unsigned long long)blocked, (unsigned long long)weak, (unsigned long long)tactical);
  return 0;
}
// <net> <exclude> <dir> <nodes> <threads> relabel <file.btd>: every row again in the same order with a fresh search (empty tables) -> dir/relabel.btd.
// Only the score changes; mates and larger values become +-3000. For controlled label experiments on the same positions.
static int relabel_main(std::shared_ptr<const nnue::Network> net, char** argv) {
  std::vector<Rec> in; Rec x;
  { std::ifstream f(argv[7], std::ios::binary); while (f.read(reinterpret_cast<char*>(&x), 32)) in.push_back(x); }
  const std::uint64_t nodes = std::strtoull(argv[4], nullptr, 10);
  std::atomic<std::size_t> next{0}, bad{0};
  auto work = [&] {
    auto s = std::make_unique<Search>(8); s->ev_.set_network(net);
    for (std::size_t i; (i = next++) < in.size();) {
      Position p;
      if (!unpack(p, in[i])) { ++bad; continue; }
      Limits l; l.nodes = nodes; s->stop = false; s->clear();
      in[i].score = std::int16_t(std::clamp(s->run(p, {}, l).score, -3000, 3000));
    }
  };
  std::vector<std::thread> t;
  for (int i = 0; i < std::atoi(argv[5]); ++i) t.emplace_back(work);
  for (auto& y : t) y.join();
  std::FILE* o = std::fopen((std::string(argv[3]) + "/relabel.btd").c_str(), "wb");
  if (!o || std::fwrite(in.data(), 32, in.size(), o) != in.size() || std::fclose(o)) return 1;
  std::printf("relabelled %zu rows, not readable %zu\n", in.size(), bad.load());
  return bad ? 1 : 0;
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
  if (argc > 7 && !std::strcmp(argv[6], "relabel")) return relabel_main(net, argv);
  if (!excluded.empty() && argc > 8 && !std::strcmp(argv[6], "decided")) return decided_main(net, excluded, argc, argv);
  const std::string dir = argv[3];
  const std::uint64_t nodes = std::strtoull(argv[4], nullptr, 10);
  const int threads = std::atoi(argv[5]);
  const bool study = !std::strcmp(argv[6], "study");
  const std::uint64_t goal = study ? std::strtoull(argv[7], nullptr, 10) : std::uint64_t(std::atof(argv[6]) * 1e6);
  const std::uint64_t seed = std::getenv("GEN_SEED") ? std::strtoull(std::getenv("GEN_SEED"), nullptr, 10) : std::uint64_t(std::chrono::system_clock::now().time_since_epoch().count());
  const std::string tag = std::to_string(seed / 10000000 % 100000000);
  static const char TYPE[] = "rsewt";
  const unsigned full_pct = std::getenv("GEN_FULL") ? unsigned(std::atoi(std::getenv("GEN_FULL"))) : 0;
  std::FILE *out[5][2] = {}, *mv[5][2] = {}, *pol[5][2][2] = {}, *log = std::fopen((dir + (study ? "/study-" : "/games-") + tag + ".txt").c_str(), "w");
  if (excluded.empty() || !log) return 1;
  const unsigned wpct = std::getenv("GEN_WPCT") ? unsigned(std::atoi(std::getenv("GEN_WPCT"))) : 0;
  const unsigned tree = std::getenv("GEN_TREE") ? unsigned(std::atoi(std::getenv("GEN_TREE"))) : 0;
  std::vector<Rec> starts;
  if (wpct) {
    std::ifstream f(std::getenv("GEN_STARTS") ? std::getenv("GEN_STARTS") : "", std::ios::binary);
    Rec x;
    while (f.read(reinterpret_cast<char*>(&x), 32)) starts.push_back(x);
    if (starts.size() < 1000) { std::puts("GEN_STARTS missing or too small"); return 1; }
    std::printf("%zu start positions, %u %% of the games\n", starts.size(), wpct);
  }
  if (!study)
    for (int t = 0; t < 5; ++t)
      for (int v = 0; v < 2; ++v) {
        if (!((t < 3) || (t == 3 && wpct) || (t == 4 && tree))) continue;
        const std::string n = std::string(v ? "val-" : "train-") + TYPE[t] + "-n" + argv[4] + "-" + tag;
        if (!(out[t][v] = std::fopen((dir + "/" + n + ".btd").c_str(), "wb")) || !(mv[t][v] = std::fopen((dir + "/" + n + ".bmv").c_str(), "wb"))) return 1;
        for (int k = 0; k < 2 && t < 4; ++k)
          if (!(pol[t][v][k] = std::fopen((dir + "/pol-" + n + (k ? ".bmv" : ".btd")).c_str(), "wb"))) return 1;
      }
  std::printf("seed %llu, %zu excluded keys, %llu nodes, %d threads\n", (unsigned long long)seed, excluded.size(), (unsigned long long)nodes, threads); std::fflush(stdout);
  std::mutex mx;
  const std::uint64_t soft = std::getenv("GEN_SOFT") ? std::strtoull(std::getenv("GEN_SOFT"), nullptr, 10) : 0;  // finish the iteration: soft limit, hard limit = nodes
  // adaptive budget: a game search with the soft limit first; continued with GEN_MORE x soft (tables kept) if its result is more than GEN_ADAPT thousandths of
  // expected score away from the static value of the net, or if it was cut while changing. Off without GEN_ADAPT.
  const double adapt = std::getenv("GEN_ADAPT") ? std::atof(std::getenv("GEN_ADAPT")) / 1000 : 0;
  const std::uint64_t more = std::getenv("GEN_MORE") ? std::strtoull(std::getenv("GEN_MORE"), nullptr, 10) : 4;
  const double minutes = std::getenv("GEN_MINUTES") ? std::atof(std::getenv("GEN_MINUTES")) : 0;
  std::atomic<std::uint64_t> all_nodes{0}, extended{0};
  // GEN_CAP / GEN_GUARD: hybrid limit, see Limits::cap_nodes; GEN_ASP: first aspiration window; GEN_HASH: MB of the game table per thread
  auto num = [](const char* k, std::uint64_t d) { const char* v = std::getenv(k); return v ? std::uint64_t(std::strtoull(v, nullptr, 10)) : d; };
  const std::uint64_t cap = num("GEN_CAP", 0), guard = std::max<std::uint64_t>(1, num("GEN_GUARD", 1)), hash_mb = num("GEN_HASH", 8), asp = num("GEN_ASP", 0);
  const bool skip_stale = std::getenv("GEN_SKIP_STALE") != nullptr;  // leave out positions whose search was cut while its result was changing
  std::atomic<std::uint64_t> searched{0}, stale{0};
  std::atomic<std::uint64_t> unfinished{0};
  std::uint64_t written = 0, blocked = 0, dup = 0, games = 0, wdl[3] = {0, 0, 0}, last = 0, per[5] = {0, 0, 0, 0, 0}, pols = 0, fulls = 0, full_wdl[3] = {0, 0, 0};
  std::vector<std::atomic<U64>> seen(study ? 1 : std::size_t(1) << 26);  // 2^32 bits; a chance collision costs at most about 1 % of the positions
  std::atomic<std::uint32_t> next{0};
  const auto t0 = std::chrono::steady_clock::now();
  auto work = [&](int id) {
    Rng rng(seed * 1000003 + std::uint64_t(id));
    Search s(hash_mb), small(1), sub(tree ? 2 : 1), deep(study ? 64 : 1);
    sub.ev_.set_network(net);
    s.ev_.set_network(net); small.ev_.set_network(net); deep.ev_.set_network(net);
    if (asp) { s.params.AspDelta = sub.params.AspDelta = int(asp); s.apply_params(); sub.apply_params(); }
    std::vector<Row> rec, inner, sharp;
    s.tree_rng ^= rng() | 1;
    while (true) {
      if (minutes > 0 && std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count() > minutes * 60) return;  // GEN_MINUTES: no new game after this time, files are closed properly
      { std::lock_guard lk(mx); if (written >= goal) return; }
      Position p;
      std::vector<U64> hist;
      const unsigned x100 = unsigned(rng() % 100);
      const int type = wpct && rng() % 100 < wpct ? 3 : x100 < 45 ? 0 : x100 < 88 ? 1 : 2;
      if (type) small.clear();
      if (!(type == 0 ? random_opening(p, hist, rng) : type == 1 ? sane_opening(p, hist, rng, small) : type == 2 ? endgame(p, rng)
                    : unpack(p, starts[rng() % starts.size()]) && sane_plies(p, hist, rng, small, 2))) continue;
      const std::uint32_t game = next++;
      s.clear();
      rec.clear(); inner.clear(); sharp.clear();
      const bool full = full_pct && !study && type < 3 && std::uint32_t(game * 2654435761u) % 100 < full_pct;
      std::string moves, lines; const std::string start = p.fen(); const char* why = "length";
      int result = 1, win[2] = {0, 0}, dead = 0;  // white's result 0..2
      std::uint64_t skip = 0, twice = 0;
      bool ok = true;
      std::vector<Row>* now = nullptr;  // where the row of the current ply went, if anywhere
      for (int ply = 0; ply < 400; ++ply) {
        if (type == 3 && __builtin_popcountll(p.occupied()) < 15) { why = "cut"; break; }  // these games are for middlegames; no result, so the wdl byte of w files is not valid
        MoveList l; generate_legal(p, l);
        if (!l.n) { why = "stalemate"; if (p.in_check()) { why = "mate"; result = p.side == WHITE ? 0 : 2; } break; }
        if (p.halfmove >= 100 || p.insufficient_material()) { why = p.halfmove >= 100 ? "fifty" : "material"; break; }
        int rep = 0;
        for (int i = 2; i <= p.halfmove && i <= int(hist.size()); i += 2) rep += hist[hist.size() - std::size_t(i)] == p.key();
        if (rep >= 2) { why = "repetition"; break; }
        Limits lim; lim.nodes = nodes; if (!study) { lim.soft_nodes = soft; lim.cap_nodes = cap; lim.cap_guard = guard; }
        s.stop = false;
        const bool pick = tree && !study && rng() % 100 < tree;
        s.tree_on = pick; s.tree_seen = 0;
        SearchResult r = s.run(p, hist, lim);
        s.tree_on = false;
        all_nodes += r.nodes;
#ifdef BT_SEARCH_STATS
        {
          const bool keep = !p.in_check() && !r.best.is_capture() && !r.best.is_promo() && std::abs(r.score) < 4000 && p.halfmove < 80, one = keep && rng() % 10 == 0;
          auto show = [&](char k, const SearchResult& z) {
            std::string o = std::string(1, k) + "|" + std::to_string(int(keep)) + "|" + std::to_string(l.n) + "|" + (one ? p.fen() : "") + "|" + std::to_string(z.nodes) + "|";
            for (const auto& i : z.its) o += std::to_string(i.depth) + "," + std::to_string(i.nodes) + "," + std::to_string(i.score) + "," + std::to_string(i.best) + "," + std::to_string(i.wasted) + "," + std::to_string(i.low) + "," + std::to_string(i.high) + ";";
            std::lock_guard lk(mx); std::fprintf(log, "%s\n", o.c_str());
          };
          show('G', r);
          if (one) { sub.clear(); sub.stop = false; show('C', sub.run(p, hist, lim)); }  // the same search with empty tables
        }
#endif
        if (adapt > 0 && !study && soft) {
          small.ev_.reset(p);
          const auto e = [](int v) { return 1.0 / (1.0 + std::exp(-double(v) / 400.0)); };
          if (r.stale || std::abs(e(r.score) - e(small.ev_.evaluate(p))) > adapt) {
            Limits big; big.nodes = std::max(nodes, more * soft * 8); big.soft_nodes = more * soft; s.stop = false;
            r = s.run(p, hist, big); all_nodes += r.nodes; ++extended;
          }
        }
        if (pick && s.tree_seen) {
          Position q = s.tree_pos;
          MoveList ql; generate_legal(q, ql);
          if (ql.n && !q.in_check() && q.halfmove < 80 && !q.insufficient_material()) {
            // The net sees neither the fifty-move counter nor the line that led here: count from zero, and use separate tables. With the tables of the game
            // search some won positions got the label 0 (draw scores that belong to the line, not to the position).
            q.halfmove = 0;
            sub.clear(); sub.stop = false;
            const SearchResult z = sub.run(q, {}, lim);
            all_nodes += z.nodes;
            const int a = std::abs(z.score);
            if (z.best != Move() && !(skip_stale && z.stale) && !z.best.is_capture() && !z.best.is_promo() && a < 4000 && (a <= 1000 || rng() % 8 == 0)) {
              const Rec x = pack(q, z.score, game);
              const std::string k = key25(x);
              const U64 h = std::hash<std::string>{}(k), bit = U64(1) << (h >> 32 & 63);
              if (excluded.count(k)) ++skip;
              else if (seen[h & (seen.size() - 1)].fetch_or(bit) & bit) ++twice;
              else { inner.push_back({x, aux(x, z, false, Move(), false, true)}); inner.back().r.wdl = UNKNOWN; }
            }
          }
        }
        if (ply == 0 && std::abs(r.score) > 300) { ok = false; break; }
        now = nullptr;
        ++searched; stale += r.stale;
        const int white = p.side == WHITE ? r.score : -r.score, a = std::abs(r.score);
        if (!(skip_stale && r.stale) && !p.in_check() && !r.best.is_capture() && !r.best.is_promo() && a < 4000 && p.halfmove < 80 && dead < 4 && (a <= 1000 || rng() % 8 == 0) && (__builtin_popcountll(p.occupied()) >= 9 || rng() & 1)) {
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
                lines += "|" + std::to_string(q.score); if (n == 200000) lines += q.best.is_capture() || q.best.is_promo() ? "|t" : "|q"; if (n == 200000) lines += r.stale ? "|S" : "|-";
              }
              if (soft) { deep.clear(); deep.stop = false; Limits d; d.nodes = 8 * soft; d.soft_nodes = soft; const SearchResult q = deep.run(p, hist, d); lines += "|" + std::to_string(q.score) + "|" + std::to_string(q.nodes) + (q.stale ? "|S" : "|-"); }
              rec.push_back({x, Aux{}}); lines += "\n";
            }
          } else {
            const U64 h = std::hash<std::string>{}(k), bit = U64(1) << (h >> 32 & 63);
            if (seen[h & (seen.size() - 1)].fetch_or(bit) & bit) ++twice; else { rec.push_back({x, aux(x, r, false, r.best, full, false)}); now = &rec; }
          }
        } else if (!study && r.best != Move() && a < 4000 && p.halfmove < 80 && (p.in_check() || r.best.is_capture() || r.best.is_promo())) {
          const Rec x = pack(p, r.score, game);
          if (!excluded.count(key25(x))) { sharp.push_back({x, aux(x, r, p.in_check(), r.best, full, false)}); now = &sharp; }
        }
        win[0] = white >= 1000 ? win[0] + 1 : 0;
        win[1] = white <= -1000 ? win[1] + 1 : 0;
        dead = ply >= 40 && std::abs(white) < 10 && __builtin_popcountll(p.occupied()) < 16 ? dead + 1 : 0;
        if (win[0] >= 4 && !full) { result = 2; why = "adjudicated-win"; break; }
        if (win[1] >= 4 && !full) { result = 0; why = "adjudicated-win"; break; }
        if (dead >= 10 && !full) { why = "adjudicated-draw"; break; }
        if (game % 200 == 0 && !study) moves += r.best.str() + " ";
        hist.push_back(p.key()); Undo u; p.make(r.best, u);
      }
      if (!ok) continue;
      // No result: games cut by us or by the length limit; and no game of type w at all, because only a special part of them ends before the cut.
      const std::uint8_t adj = std::strncmp(why, "adjudicated", 11) ? 0 : 16;  // decided by our own evaluation, not by the rules
      const bool none = type == 3 || !std::strcmp(why, "length") || !std::strcmp(why, "cut");
      unfinished += none;
      if (adj && now) now->back().a.played = 0;
      const bool natural = !std::strcmp(why, "mate") || !std::strcmp(why, "stalemate") || !std::strcmp(why, "material");
      const bool claim = !std::strcmp(why, "repetition") || !std::strcmp(why, "fifty");
      for (auto* z : {&rec, &sharp})
        for (Row& r : *z) if (natural && !none) r.a.flags |= F_NATURAL;
      for (auto* z : {&rec, &sharp})
        for (Row& r : *z) r.r.wdl = none ? UNKNOWN : claim ? 33 : std::uint8_t(adj + (r.r.stm == 0 ? result : 2 - result));
      std::lock_guard lk(mx);
      if (study) std::fputs(lines.c_str(), log);
      else {
        const int v = game % 100 == 7;
        for (const Row& r : rec) { std::fwrite(&r.r, 32, 1, out[type][v]); std::fwrite(&r.a, 8, 1, mv[type][v]); }
        for (const Row& r : inner) { std::fwrite(&r.r, 32, 1, out[4][v]); std::fwrite(&r.a, 8, 1, mv[4][v]); }
        for (const Row& r : sharp) { std::fwrite(&r.r, 32, 1, pol[type][v][0]); std::fwrite(&r.a, 8, 1, pol[type][v][1]); }
        pols += sharp.size();
        if (full) { ++fulls; if (!none) ++full_wdl[result]; }
        if (game % 200 == 0) {
          std::fprintf(log, "%c|%s|%s|%d|%s|", TYPE[type], start.c_str(), moves.c_str(), result, why);
          for (const auto* z : {&rec, &sharp})
            for (const Row& r : *z) std::fprintf(log, "%016llx:%d:%d:%d:%d:%d:%d ", (unsigned long long)r.r.occ, r.r.stm, r.r.score, r.r.wdl, r.a.best, r.a.played, r.a.flags);
          std::fputc('\n', log);
        }
      }
      written += rec.size() + inner.size(); per[type] += rec.size(); per[4] += inner.size(); blocked += skip; dup += twice; ++games; if (!none) ++wdl[result];
      if (written - last >= 500000) {
        last = written;
        for (auto& o : out) for (auto* f : o) if (f) std::fflush(f);
        for (auto& o : mv) for (auto* f : o) if (f) std::fflush(f);
        for (auto& o : pol) for (auto& q : o) for (auto* f : q) if (f) std::fflush(f);
        std::fflush(log);
        const double h = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count() / 3600;
        std::printf("%.1f M positions (r %.1f s %.1f e %.1f w %.1f t %.1f), %llu games (white %llu draw %llu black %llu no result %llu), %llu excluded, %llu duplicates, %.2f M/h\n", double(written) / 1e6, double(per[0]) / 1e6,
                    double(per[1]) / 1e6, double(per[2]) / 1e6, double(per[3]) / 1e6, double(per[4]) / 1e6, (unsigned long long)games, (unsigned long long)wdl[2], (unsigned long long)wdl[1], (unsigned long long)wdl[0], (unsigned long long)unfinished.load(), (unsigned long long)blocked,
                    (unsigned long long)dup, double(written) / 1e6 / h);
        std::printf("  moves only %llu; full games %llu (white %llu draw %llu black %llu)\n", (unsigned long long)pols, (unsigned long long)fulls, (unsigned long long)full_wdl[2], (unsigned long long)full_wdl[1], (unsigned long long)full_wdl[0]);
        std::fflush(stdout);
      }
    }
  };
  std::vector<std::thread> t;
  for (int i = 0; i < threads; ++i) t.emplace_back(work, i);
  for (auto& x : t) x.join();
  for (auto& o : out) for (auto* f : o) if (f) std::fclose(f);
  for (auto& o : mv) for (auto* f : o) if (f) std::fclose(f);
  for (auto& o : pol) for (auto& q : o) for (auto* f : q) if (f) std::fclose(f);
  std::printf("moves only %llu; full games %llu (white %llu draw %llu black %llu)\n", (unsigned long long)pols, (unsigned long long)fulls, (unsigned long long)full_wdl[2], (unsigned long long)full_wdl[1], (unsigned long long)full_wdl[0]);
  std::fclose(log);
  std::printf("searches cut while changing: %llu of %llu\n", (unsigned long long)stale.load(), (unsigned long long)searched.load());
  std::printf("nodes %llu, extended %llu of %llu\n", (unsigned long long)all_nodes.load(), (unsigned long long)extended.load(), (unsigned long long)searched.load());
  std::printf("finished: %llu positions (r %llu s %llu e %llu w %llu t %llu), %llu games (white %llu draw %llu black %llu no result %llu), %llu excluded, %llu duplicates\n", (unsigned long long)written, (unsigned long long)per[0],
              (unsigned long long)per[1], (unsigned long long)per[2], (unsigned long long)per[3], (unsigned long long)per[4], (unsigned long long)games, (unsigned long long)wdl[2], (unsigned long long)wdl[1], (unsigned long long)wdl[0], (unsigned long long)unfinished.load(), (unsigned long long)blocked, (unsigned long long)dup);
}
