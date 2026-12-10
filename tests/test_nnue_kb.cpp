// BT-A2 (king buckets, Finny tables, material output buckets): format round trip, feature mapping, incremental == full refresh over random
// games, scalar == AVX2, Finny statistics. Random (untrained) networks only.
#include <cstdio>
#include <cstring>
#include <set>
#include <string>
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

static nnue::Network make_kb(int hidden, std::uint64_t seed, std::uint32_t scheme, std::uint32_t act = 1) {
  using namespace nnue;
  testutil::Rng r(seed);
  Network n;
  n.hidden = hidden; n.arch = 2; n.num_features = NUM_FEATURES_KB; n.bucket_scheme = scheme; n.activation = act;
  n.l0w = aligned_array<std::int16_t>(std::size_t(NUM_FEATURES_KB) * hidden);
  n.l0b = aligned_array<std::int16_t>(hidden);
  n.l1w = aligned_array<std::int16_t>(std::size_t(BUCKETS) * n.l1_inputs());
  n.l1b = aligned_array<std::int32_t>(BUCKETS);
  for (std::size_t i = 0; i < std::size_t(NUM_FEATURES_KB) * hidden; ++i) n.l0w[i] = std::int16_t(r.range(-120, 120));
  for (int i = 0; i < hidden; ++i) n.l0b[i] = std::int16_t(r.range(-120, 120));
  for (std::size_t i = 0; i < std::size_t(BUCKETS) * n.l1_inputs(); ++i) n.l1w[i] = std::int16_t(r.range(-90, 90));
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
  // pairwise activation (BT-A2 only)
  for (int H : {32, 128, 256, 512}) {
    auto n = make_kb(H, 70 + H, 0, 2);
    auto img = nnue::serialise(n);
    check(img.size() == nnue::HEADER_BYTES + nnue::payload_bytes(H, nnue::NUM_FEATURES_KB, 2), "pairwise file size H=" + std::to_string(H));
    std::string err;
    auto back = nnue::load_memory(img.data(), img.size(), err);
    check(back && back->activation == 2 && back->l1_inputs() == H && nnue::serialise(*back) == img, "pairwise round trip H=" + std::to_string(H) + " " + err);
  }
  {
    auto n = make_kb(48, 5, 0, 2);  // 48 is not a multiple of 32
    auto img = nnue::serialise(n);
    std::string err;
    check(nnue::load_memory(img.data(), img.size(), err) == nullptr, "pairwise with H not divisible by 32 rejected");
    auto v1 = testutil::make_network(32, 5);
    auto b1 = nnue::serialise(v1);
    b1[28] = 2;  // activation 2 in a v1 file
    check(nnue::load_memory(b1.data(), b1.size(), err) == nullptr, "pairwise in a v1 file rejected");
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

static void test_extreme() {  // saturated accumulators and contract-maximum output weights: scalar == AVX2 (no int16/int32 overflow in the kernels)
  for (std::uint32_t act : {1u, 2u}) {
    for (int H : {32, 512}) {
      auto n = make_kb(H, 3, 0, act);
      for (int i = 0; i < nnue::BUCKETS * n.l1_inputs(); ++i) n.l1w[i] = (i & 1) ? 128 : -128;
      for (int i = 0; i < nnue::BUCKETS * n.l1_inputs(); ++i) n.l1w[i] = 128;
      std::vector<std::int16_t> a(H, 255), b(H), c(H);
      for (int i = 0; i < H; ++i) { b[i] = std::int16_t(i % 3 == 0 ? 32767 : (i % 3 == 1 ? -32768 : 200)); c[i] = std::int16_t(300 - i); }
      for (int bk = 0; bk < nnue::BUCKETS; ++bk) {
        for (auto* x : {&a, &b, &c})
          for (auto* y : {&a, &b, &c})
            check(nnue::evaluate_scalar(n, x->data(), y->data(), bk) == nnue::evaluate_avx2(n, x->data(), y->data(), bk),
                  "extreme scalar == avx2 act " + std::to_string(act) + " H " + std::to_string(H));
      }
    }
  }
}

static void test_lazy_refresh_special_moves() {
  const struct { const char* fen; const char* move; } cases[] = {
    {"r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1g1"},
    {"r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1c1"},
    {"r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1", "e8g8"},
    {"r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1", "e8c8"},
    {"4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1", "e5d6"},
    {"4k3/P7/8/8/8/8/8/4K3 w - - 0 1", "a7a8n"},
    {"1r2k3/P7/8/8/8/8/8/4K3 w - - 0 1", "a7b8q"},
    {"4k3/8/8/8/8/8/8/4K3 w - - 0 1", "e1f1"},
    {"4k3/8/8/8/8/8/8/4K3 w - - 0 1", "e1d1"},
    {"4k3/8/8/8/8/8/3r4/4K3 w - - 0 1", "e1d2"}
  };
  for (bool finny : {false,true}) for (unsigned act : {1u,2u}) {
    Evaluator::set_finny(finny);
    auto net=std::make_shared<nnue::Network>(make_kb(256,137,1,act));
    Evaluator ev;ev.set_network(net);
    for(auto c:cases) {
      Position p;p.set_fen(c.fen);ev.reset(p);
      const auto m=parse_uci_move(p,c.move);
      check(m.v!=0,std::string("valid special move: ")+c.move);
      if(!m.v)continue;
      int before=ev.evaluate(p);Undo u;ev.push(p,m);p.make(m,u);
      check(ev.top_matches_refresh(p),std::string("special move refresh: ")+c.move);
      p.unmake(m,u);ev.pop();
      check(ev.top_matches_refresh(p)&&ev.evaluate(p)==before,std::string("special move pop: ")+c.move);
    }
  }
  Evaluator::set_finny(true);
}

// Delay all materialization while crossing a king bucket, then unmake to
// invalid ancestors and visit a different sibling after partially unwinding.
static void test_deferred_chain() {
  for (bool finny : {false,true}) for (bool simd : {false,true}) {
    Evaluator::set_finny(finny);
    nnue::set_simd_enabled(simd);
    auto net=std::make_shared<nnue::Network>(make_kb(256,123,1,2));
    Evaluator ev;
    ev.set_network(net);
    Position p;
    p.set_fen("4k3/8/8/8/8/8/8/R3K2R w KQ - 0 1");
    ev.reset(p);
    const auto initial=ev.refreshes();
    const char* path[]={"e1d1","e8d8","d1c1","d8c8","c1d1","c8d8"};
    Move moves[6]; Undo undo[6];
    for (int i=0;i<6;++i) {
      moves[i]=parse_uci_move(p,path[i]);
      check(moves[i]!=Move(),"deferred move legal");
      ev.push(p,moves[i]);p.make(moves[i],undo[i]);
    }
    check(ev.refreshes()==initial,"push does not refresh buckets");
    Undo nu;
    ev.push_null();p.make_null(nu);
    check(ev.top_matches_refresh(p),"deferred bucket changes and null");
    p.unmake_null(nu);ev.pop();
    for (int i=5;i>=0;--i) {
      p.unmake(moves[i],undo[i]);ev.pop();
      check(ev.top_matches_refresh(p),"deferred ancestor after pop");
      MoveList l;generate_legal(p,l);
      if (l.n) {
        auto m=l.m[l.n-1]; Undo u;
        ev.push(p,m);p.make(m,u);
        check(ev.top_matches_refresh(p),"deferred sibling after pop");
        p.unmake(m,u);ev.pop();
      }
    }
  }
  Evaluator::set_finny(true);
  nnue::set_simd_enabled(true);
}

int main() {
  test_deferred_chain();
  test_lazy_refresh_special_moves();
  test_extreme();
  test_mapping();
  test_format();
  for (std::uint32_t scheme : {0u, 1u}) {
   for (std::uint32_t act : {1u, 2u}) {
    for (int H : {32, 256}) {
      auto img = nnue::serialise(make_kb(H, 99 + H + scheme + act, scheme, act));
      std::string err;
      std::shared_ptr<const nnue::Network> net = nnue::load_memory(img.data(), img.size(), err);
      check(net != nullptr, "load " + err);
      if (!net) continue;
      long nodes = 0, mism = 0, simd_diff = 0;
      playout(net, 1234 + H, H == 32 ? 60 : 25, nodes, mism, simd_diff);
      std::printf("H=%d scheme=%u act=%u: %ld nodes, %ld incremental/refresh mismatches, %ld scalar/avx2 differences\n", H, scheme, act, nodes, mism, simd_diff);
      check(mism == 0, "incremental accumulators equal full refresh");
      check(simd_diff == 0, "scalar == AVX2");
    }
   }
  }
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

