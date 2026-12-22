// BT-A2 (king buckets, Finny tables, material output buckets): format round trip, feature mapping, incremental == full refresh over random
// games, scalar == AVX2, Finny statistics. Random (untrained) networks only.
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <set>
#include <string>
#include <vector>
#include <utility>
#include <memory>
#include "search.hpp"
#include "evaluator.hpp"
#include "movegen.hpp"
#include "nnue.hpp"
#include "nnue_testutil.hpp"
#include "position.hpp"

using namespace bt;
static int g_fail = 0;
static void check(bool ok, const std::string& what) {
  if (!ok) { ++g_fail; std::printf("FAIL: %s\n", what.c_str()); }
}

static nnue::Network make_kb(int hidden, std::uint64_t seed, std::uint32_t scheme, bool mirrored = false) {
  using namespace nnue;
  testutil::Rng r(seed);
  Network n;
  n.hidden = hidden; n.arch = 2; n.num_features = NUM_FEATURES_KB; n.bucket_scheme = scheme; n.mirrored = mirrored;
  n.l0w = aligned_array<std::int16_t>(std::size_t(NUM_FEATURES_KB) * hidden);
  n.l0b = aligned_array<std::int16_t>(hidden);
  n.l1w = aligned_array<std::int16_t>(std::size_t(BUCKETS) * 2 * hidden);
  n.l1b = aligned_array<std::int32_t>(BUCKETS);
  for (std::size_t i = 0; i < std::size_t(NUM_FEATURES_KB) * hidden; ++i) n.l0w[i] = std::int16_t(r.range(-120, 120));
  for (int i = 0; i < hidden; ++i) n.l0b[i] = std::int16_t(r.range(-120, 120));
  for (std::size_t i = 0; i < std::size_t(BUCKETS) * 2 * hidden; ++i) n.l1w[i] = std::int16_t(r.range(-90, 90));
  for (int k = 0; k < BUCKETS; ++k) n.l1b[k] = r.range(-3000000, 3000000);
  for (auto& b : n.provenance) b = std::uint8_t(r.next());
  return n;
}

static void test_mapping() {
  for (int persp = 0; persp < 2; ++persp) {
    std::set<int> buckets;
    for (int k = 0; k < 64; ++k) {
      const auto ks = nnue::king_state(persp, k);
      const int o = persp == 0 ? k : (k ^ 56);
      check(ks.bucket >= 0 && ks.bucket < nnue::KING_BUCKETS, "bucket range");
      check(ks.bucket == ((o >> 3) >> 1) * 2 + ((o & 7) >> 2) && !ks.mirror, "bucket = rank pair x board half, no mirroring");
      buckets.insert(ks.bucket);
      std::set<int> idx;
      for (int pc = 0; pc < 12; ++pc)
        for (int sq = 0; sq < 64; ++sq) idx.insert(nnue::feature_index_kb(persp, pc, sq, ks));
      check(idx.size() == 768, "768 distinct features per king state");
      check(*idx.begin() >= ks.bucket * 768 && *idx.rbegin() < (ks.bucket + 1) * 768, "features inside the bucket block");
      // widening: the A2 index of a piece is bucket*768 + the A1 index (exact copy of an A1 net per bucket)
      check(nnue::feature_index_kb(persp, 3, 10, ks) == ks.bucket * 768 + nnue::feature_index(persp, 3, 10), "A2 index = bucket block + A1 index");
    }
    check(int(buckets.size()) == 8, "all 8 king buckets used");
  }
}

static void test_format() {
  for (std::uint32_t scheme : {0u, 1u}) {
    for (int H : {16, 128, 256, 512}) {
      auto n = make_kb(H, 7 + H, scheme);
      auto img = nnue::serialise(n);
      check(img.size() == nnue::HEADER_BYTES + nnue::payload_bytes(H, nnue::NUM_FEATURES_KB), "v2 file size H=" + std::to_string(H));
      std::string err;
      auto back = nnue::load_memory(img.data(), img.size(), err);
      check(back != nullptr, "v2 loads: " + err);
      if (!back) continue;
      check(back->arch == 2 && back->bucket_scheme == scheme && back->hidden == H, "v2 fields round-trip");
      check(nnue::serialise(*back) == img, "v2 serialise(load(x)) == x");
      auto bad = img;
      bad[44] = 2;  // unknown scheme
      check(nnue::load_memory(bad.data(), bad.size(), err) == nullptr, "unknown bucket scheme rejected");
      bad = img;
      bad[200] ^= 1;
      check(nnue::load_memory(bad.data(), bad.size(), err) == nullptr, "corrupt payload rejected");
    }
  }
  for (int H : {768, 1024}) {
    auto legacy_wide = nnue::serialise(make_kb(H, 5 + H, 0));
    std::string e;
    const bool rejected = nnue::load_memory(legacy_wide.data(), legacy_wide.size(), e) == nullptr;
    check(rejected && e.find("invalid hidden size for format version") != std::string::npos,
          "legacy BT-A2 v2 rejects H" + std::to_string(H) + " at the version-width check");
  }
  // BT-A3 v3 supports widths above H512; test its lower, intermediate and upper boundaries
  // with both output-bucket schemes instead of constructing unsupported wide v2 fixtures.
  for (std::uint32_t scheme : {0u, 1u}) {
    for (int H : {528, 768, 1024}) {
      auto a3 = nnue::serialise(make_kb(H, 5 + H + scheme, scheme, true));
      check(a3[4] == 3 && a3[8] == 3, "wide mirrored H" + std::to_string(H) + " uses BTNN-v3/arch3");
      std::string e;
      auto back = nnue::load_memory(a3.data(), a3.size(), e);
      check(back != nullptr, "BT-A3 v3 H" + std::to_string(H) + " loads: " + e);
      if (back) {
        check(back->hidden == H && back->bucket_scheme == scheme && back->mirrored,
              "BT-A3 v3 fields round-trip H" + std::to_string(H));
        check(nnue::serialise(*back) == a3, "BT-A3 v3 serialise(load(x)) == x H" + std::to_string(H));
      }
    }
  }
  // Mutate only hidden-size header fields to prove the v3 lower and upper limits are enforced.
  {
    auto wide = nnue::serialise(make_kb(528, 91, 0, true));
    wide[20] = 0; wide[21] = 2; wide[22] = 0; wide[23] = 0;  // 512
    std::string e;
    const bool rejected = nnue::load_memory(wide.data(), wide.size(), e) == nullptr;
    check(rejected && e.find("invalid hidden size for format version") != std::string::npos,
          "BT-A3 v3 rejects H512 at the lower format boundary");
  }
  {
    auto wide = nnue::serialise(make_kb(1024, 92, 0, true));
    wide[20] = 0x10; wide[21] = 0x04; wide[22] = 0; wide[23] = 0;  // 1040
    std::string e;
    const bool rejected = nnue::load_memory(wide.data(), wide.size(), e) == nullptr;
    check(rejected && e.find("invalid hidden size for format version") != std::string::npos,
          "BT-A3 v3 rejects H1040 above the supported maximum");
  }
  // v1 networks are unchanged
  auto v1 = testutil::make_network(32, 5);
  auto img = nnue::serialise(v1);
  std::string err;
  auto back = nnue::load_memory(img.data(), img.size(), err);
  check(back && back->arch == 1 && back->num_features == 768, "v1 still loads");
}

static void playout(const std::shared_ptr<const nnue::Network>& net, std::uint64_t seed, int games, long& nodes, long& mism, long& simd_diff) {
  testutil::Rng r(seed);
  Evaluator ev;
  ev.set_network(net);
  for (int g = 0; g < games; ++g) {
    Position pos;
    ev.reset(pos);
    int plies = 0;
    std::vector<Move> hist;
    std::vector<Undo> und(400);
    for (; plies < 160; ++plies) {
      MoveList ml;
      generate_legal(pos, ml);
      if (ml.n == 0) break;
      ++nodes;
      if (!ev.top_matches_refresh(pos)) ++mism;
      nnue::set_simd_enabled(true);
      const int a = ev.evaluate(pos);
      nnue::set_simd_enabled(false);
      const int b = ev.evaluate(pos);
      nnue::set_simd_enabled(true);
      if (a != b) ++simd_diff;
      if (r.range(0, 9) == 0) {  // null move and back (never in check)
        if (!pos.in_check()) {
          Undo u;
          ev.push_null(); pos.make_null(u);
          if (!ev.top_matches_refresh(pos)) ++mism;
          pos.unmake_null(u); ev.pop();
        }
      }
      Move m = ml.m[r.range(0, ml.n - 1)];
      ev.push(pos, m);
      pos.make(m, und[plies]);
      hist.push_back(m);
    }
    // unwind half of the game to test pop
    for (int k = int(hist.size()) / 2; k > 0; --k) {
      ev.pop(); pos.unmake(hist.back(), und[hist.size() - 1]); hist.pop_back();
      if (!ev.top_matches_refresh(pos)) ++mism;
    }
  }
}

static bool lazy_pair_matches(const Position& pos, Evaluator& eager, Evaluator& lazy) {
  const int a = eager.evaluate(pos), b = lazy.evaluate(pos);
  return a == b && eager.top_matches_refresh(pos) && lazy.top_matches_refresh(pos) &&
         eager.evaluate(pos) == lazy.evaluate(pos);
}

static bool lazy_sequence_matches(const std::shared_ptr<const nnue::Network>& net, const char* fen,
                                  const std::vector<std::string>& moves) {
  Position pos;
  if (!pos.set_fen(fen)) return false;
  Evaluator eager, lazy;
  eager.set_network(net); lazy.set_network(net); lazy.set_lazy_accumulator(true);
  eager.reset(pos); lazy.reset(pos);
  if (!lazy_pair_matches(pos, eager, lazy)) return false;
  std::vector<std::pair<Move, Undo>> history;
  for (const std::string& uci : moves) {
    const Move m = parse_uci_move(pos, uci);
    MoveList legal;
    generate_legal(pos, legal);
    bool found = false;
    for (Move candidate : legal) found |= candidate == m;
    if (m == Move() || !found) return false;
    Undo u;
    eager.push(pos, m); lazy.push(pos, m);
    pos.make(m, u);
    history.push_back({m, u});
  }
  // Prove the path deferred at least one perspective and did not update it eagerly.
  if (lazy.lazy_deferred_updates() == 0 || lazy.lazy_materializations() != 0) return false;
  // The entire chain above is intentionally not evaluated. This forces lazy mode
  // to resolve accumulated deltas only when the final position is first needed.
  if (!lazy_pair_matches(pos, eager, lazy) || lazy.lazy_materializations() == 0) return false;
  while (!history.empty()) {
    const auto item = history.back();
    pos.unmake(item.first, item.second);
    eager.pop(); lazy.pop();
    history.pop_back();
    if (!lazy_pair_matches(pos, eager, lazy)) return false;
  }
  return true;
}

static bool lazy_random_chain_matches(const std::shared_ptr<const nnue::Network>& net, std::uint64_t seed) {
  Position pos;
  Evaluator eager, lazy;
  eager.set_network(net); lazy.set_network(net); lazy.set_lazy_accumulator(true);
  eager.reset(pos); lazy.reset(pos);
  testutil::Rng rng(seed);
  std::vector<std::pair<Move, Undo>> history;
  for (int ply = 0; ply < 128; ++ply) {
    MoveList legal;
    generate_legal(pos, legal);
    if (legal.n == 0) break;
    const Move m = legal.m[rng.range(0, legal.n - 1)];
    Undo u;
    eager.push(pos, m); lazy.push(pos, m);
    pos.make(m, u);
    history.push_back({m, u});
  }
  if (history.size() < 48 || lazy.lazy_deferred_updates() == 0 || lazy.lazy_materializations() != 0) return false;
  if (!lazy_pair_matches(pos, eager, lazy) || lazy.lazy_materializations() == 0) return false;
  // Reverse through every older frame to exercise restored source/eval cache state.
  while (!history.empty()) {
    const auto item = history.back();
    pos.unmake(item.first, item.second);
    eager.pop(); lazy.pop();
    history.pop_back();
    if (!lazy_pair_matches(pos, eager, lazy)) return false;
  }
  return true;
}

static bool lazy_null_matches(const std::shared_ptr<const nnue::Network>& net) {
  Position pos;
  Evaluator eager, lazy;
  eager.set_network(net); lazy.set_network(net); lazy.set_lazy_accumulator(true);
  eager.reset(pos); lazy.reset(pos);
  if (pos.in_check()) return false;
  Undo u;
  eager.push_null(); lazy.push_null();
  pos.make_null(u);
  const bool same = lazy_pair_matches(pos, eager, lazy);
  const bool null_was_aliased = lazy.lazy_null_aliases() == 1;
  pos.unmake_null(u);
  eager.pop(); lazy.pop();
  return same && null_was_aliased && lazy_pair_matches(pos, eager, lazy);
}

static bool lazy_search_matches(const std::shared_ptr<const nnue::Network>& net) {
  Position pos;
  if (!pos.set_fen("4k3/8/8/8/8/8/4r3/4K3 w - - 0 1") || !pos.in_check()) return false;
  auto eager = std::make_unique<Search>(1);
  auto lazy = std::make_unique<Search>(1);
  eager->ev_.set_network(net);
  lazy->ev_.set_network(net);
  lazy->ev_.set_lazy_accumulator(true);
  Limits limits;
  limits.nodes = 6000;
  Evaluator::set_verify(true);
  eager->stop = lazy->stop = false;
  const SearchResult a = eager->run(pos, {}, limits);
  const SearchResult b = lazy->run(pos, {}, limits);
  const long mismatches = Evaluator::verify_mismatches();
  Evaluator::set_verify(false);
  return mismatches == 0 && lazy->ev_.lazy_deferred_updates() > 0 &&
         lazy->ev_.lazy_materializations() > 0 && a.nodes > 0 && b.nodes > 0 &&
         a.best == b.best && a.score == b.score && a.depth == b.depth &&
         a.nodes == b.nodes && a.pv == b.pv;
}

static void test_lazy_parity() {
  const char* castle_fen = "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1";
  const char* ep_fen = "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1";
  const char* promo_fen = "4k3/P7/8/8/8/8/8/4K3 w - - 0 1";
  const char* mirror_fen = "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1";
  for (std::uint32_t scheme : {0u, 1u}) {
    for (int H : {512, 768, 1024}) {
      auto image = nnue::serialise(make_kb(H, 717 + H + scheme, scheme, true));
      std::string err;
      auto net = nnue::load_memory(image.data(), image.size(), err);
      check(net != nullptr, "lazy parity A3 network loads H" + std::to_string(H) + ": " + err);
      if (!net) continue;
      check(image[4] == (H > 512 ? 3 : 2) && image[8] == (H > 512 ? 3 : 2),
            "lazy parity fixture serializes with the compatible BT-A3 header H" + std::to_string(H));
      check(net->mirrored && net->num_features == nnue::NUM_FEATURES_KB && net->hidden == H,
            "lazy parity fixture loads as mirrored king-bucket network H" + std::to_string(H));
      check(lazy_sequence_matches(net, castle_fen, {"e1g1"}), "lazy/eager white king-side castling parity H" + std::to_string(H));
      check(lazy_sequence_matches(net, castle_fen, {"e1c1"}), "lazy/eager white queen-side castling parity H" + std::to_string(H));
      const char* black_castle_fen = "r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1";
      check(lazy_sequence_matches(net, black_castle_fen, {"e8g8"}), "lazy/eager black king-side castling parity H" + std::to_string(H));
      check(lazy_sequence_matches(net, black_castle_fen, {"e8c8"}), "lazy/eager black queen-side castling parity H" + std::to_string(H));
      check(lazy_sequence_matches(net, ep_fen, {"e5d6"}), "lazy/eager en-passant parity H" + std::to_string(H));
      for (const char* suffix : {"q", "r", "b", "n"})
        check(lazy_sequence_matches(net, promo_fen, {std::string("a7a8") + suffix}),
              std::string("lazy/eager promotion ") + suffix + " parity H" + std::to_string(H));
      check(lazy_sequence_matches(net, mirror_fen,
             {"e1d1", "e8d8", "d1c1", "d8c8", "c1d1", "c8d8", "d1e1", "d8e8"}),
            "lazy/eager king mirror and bucket transition parity H" + std::to_string(H));
      check(lazy_random_chain_matches(net, 0xA30000ULL + H + scheme),
            "lazy/eager long deferred random chain and unwind H" + std::to_string(H));
      check(lazy_null_matches(net), "lazy/eager null-move parity H" + std::to_string(H));
      check(lazy_search_matches(net), "lazy/eager real search and check-evasion parity H" + std::to_string(H));
    }
  }
}

int main() {
  test_mapping();
  test_format();
  for (std::uint32_t scheme : {0u, 1u}) {
    struct WidthCase { int hidden; bool mirrored; };
    const WidthCase cases[] = {{32, false}, {256, false}, {512, false}, {528, true}, {768, true}, {1024, true}};
    for (const auto& test : cases) {
      const int H = test.hidden;
      auto img = nnue::serialise(make_kb(H, 99 + H + scheme, scheme, test.mirrored));
      std::string err;
      std::shared_ptr<const nnue::Network> net = nnue::load_memory(img.data(), img.size(), err);
      check(net != nullptr, "load H" + std::to_string(H) + ": " + err);
      if (!net) continue;
      check(net->hidden == H && net->mirrored == test.mirrored,
            "loaded architecture matches requested width/mirror H" + std::to_string(H));
      long nodes = 0, mism = 0, simd_diff = 0;
      const int games = H == 32 ? 60 : (H == 256 ? 25 : 1);
      playout(net, 1234 + H + scheme, games, nodes, mism, simd_diff);
      std::printf("H=%d scheme=%u mirror=%d: %ld nodes, %ld incremental/refresh mismatches, %ld scalar/avx2 differences\n",
                  H, scheme, int(test.mirrored), nodes, mism, simd_diff);
      check(mism == 0, "incremental accumulators equal full refresh H" + std::to_string(H));
      check(simd_diff == 0, "scalar == AVX2 H" + std::to_string(H));
    }
  }
  test_lazy_parity();
  // Finny statistics: king walks must hit the cache
  {
    auto img = nnue::serialise(make_kb(32, 3, 0));
    std::string err;
    std::shared_ptr<const nnue::Network> net = nnue::load_memory(img.data(), img.size(), err);
    long nodes = 0, mism = 0, sd = 0;
    Evaluator ev;
    ev.set_network(net);
    Position pos;
    pos.set_fen("4k3/8/8/8/8/8/8/R3K2R w KQ - 0 1");
    ev.reset(pos);
    Undo u[8];
    const char* walk[] = {"e1d1", "e8d8", "d1c1", "d8c8", "c1d1", "c8d8", "d1e1", "d8e8", "e1d1", "e8d8", "d1c1", "d8c8"};
    int k = 0;
    for (const char* w : walk) {
      Move m = parse_uci_move(pos, w);
      check(m.v != 0, std::string("walk move ") + w);
      ev.push(pos, m); pos.make(m, u[k % 8]); ++k;
      check(ev.top_matches_refresh(pos), "walk accumulators");
      // keep the stack shallow
      Undo uu; (void)uu;
    }
    std::printf("Finny: %ld refreshes, %ld cache hits\n", ev.refreshes(), ev.finny_hits());
    check(ev.finny_hits() > 0, "Finny table is used");
    (void)nodes; (void)mism; (void)sd;
  }
  std::printf(g_fail ? "FAILED (%d)\n" : "OK\n", g_fail);
  return g_fail ? 1 : 0;
}
