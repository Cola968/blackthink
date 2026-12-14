// N6 NNUE optimisation identity test: every optimised path must return the SAME integers as the reference.
//  1. evaluate_avx2 == evaluate_scalar over random and extreme accumulators, H = 16..512 (incl. H not a multiple of 32).
//  2. Evaluator lazy == eager == independent scalar refresh, bit for bit, over random make/unmake/null playouts with random evaluate
//     skipping (deferred chains), king-bucket changes, castling, en passant, promotions; arch 1 and arch 2, Finny on/off.
#include <cstdio>
#include <cstring>
#include <vector>
#include "evaluator.hpp"
#include "movegen.hpp"
#include "nnue_testutil.hpp"
using namespace bt;

static std::shared_ptr<const nnue::Network> make_a2(int H, std::uint64_t seed, int mode) {
  testutil::Rng r(seed);
  auto n = std::make_shared<nnue::Network>();
  n->hidden = H; n->arch = 2; n->num_features = nnue::NUM_FEATURES_KB; n->bucket_scheme = std::uint32_t(seed & 1);
  n->l0w = nnue::aligned_array<std::int16_t>(std::size_t(nnue::NUM_FEATURES_KB) * H);
  n->l0b = nnue::aligned_array<std::int16_t>(H);
  n->l1w = nnue::aligned_array<std::int16_t>(std::size_t(nnue::BUCKETS) * 2 * H);
  n->l1b = nnue::aligned_array<std::int32_t>(nnue::BUCKETS);
  const int w0 = mode == 0 ? 120 : 505, w1 = mode == 0 ? 90 : 128;
  for (std::size_t i = 0; i < std::size_t(nnue::NUM_FEATURES_KB) * H; ++i) n->l0w[i] = std::int16_t(mode == 0 ? r.range(-w0, w0) : (r.next() & 1 ? w0 : -w0));
  for (int i = 0; i < H; ++i) n->l0b[i] = std::int16_t(mode == 0 ? r.range(-120, 120) : 255);
  for (std::size_t i = 0; i < std::size_t(nnue::BUCKETS) * 2 * H; ++i) n->l1w[i] = std::int16_t(mode == 0 ? r.range(-w1, w1) : (r.next() & 1 ? w1 : -w1));
  for (int k = 0; k < nnue::BUCKETS; ++k) n->l1b[k] = mode == 0 ? r.range(-3000000, 3000000) : r.range(-2000000000, 2000000000);
  return n;
}

static long g_fail = 0;
#define CHECK(c, ...) do { if (!(c)) { ++g_fail; if (g_fail < 20) { std::printf("FAIL %s:%d ", __FILE__, __LINE__); std::printf(__VA_ARGS__); std::printf("\n"); } } } while (0)

static void kernel_identity() {
  testutil::Rng r(77);
  for (int H : {16, 32, 48, 64, 112, 256, 480, 512}) {
    auto net = testutil::make_network(H, 3, 1);  // extreme output weights
    auto net0 = testutil::make_network(H, 4, 0);
    std::vector<std::int16_t> a(H), b(H);
    for (int it = 0; it < 20000; ++it) {
      const int kind = it % 4;
      for (int i = 0; i < H; ++i) {
        auto gen = [&]() -> std::int16_t {
          switch (kind) {
            case 0: return std::int16_t(r.range(-32768, 32767));
            case 1: return std::int16_t(r.range(-300, 600));
            case 2: return std::int16_t(r.next() & 1 ? 255 : 0);
            default: return std::int16_t(r.range(200, 255));
          }
        };
        a[i] = gen(); b[i] = gen();
      }
      const int bucket = int(r.next() & 7);
      for (const auto* n : {&net, &net0})
        CHECK(nnue::evaluate_avx2(*n, a.data(), b.data(), bucket) == nnue::evaluate_scalar(*n, a.data(), b.data(), bucket), "H=%d it=%d", H, it);
    }
  }
}

static void evaluator_identity(std::shared_ptr<const nnue::Network> net, bool finny, const char* name) {
  static const char* FENS[] = {Position::START_FEN, "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
      "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
      "4k3/8/8/8/8/8/8/R3K2R w KQ - 0 1", "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", "8/P6k/8/8/8/8/p6K/8 w - - 0 1",
      "r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4"};
  Evaluator::set_finny(finny);
  testutil::Rng r(1234 + (finny ? 1 : 0));
  long evals = 0, mismatches = 0, king_changes = 0;
  for (int game = 0; game < 120; ++game) {
    Position pos; pos.set_fen(FENS[game % 8]);
    Evaluator ea, eb;  // eager, lazy
    ea.set_network(net); eb.set_network(net);
    Evaluator::set_lazy(false); ea.reset(pos);
    Evaluator::set_lazy(true); eb.reset(pos);
    struct Frame { Move m; Undo u; bool null; };
    std::vector<Frame> st;
    for (int step = 0; step < 220; ++step) {
      const bool can_pop = !st.empty();
      const int act = int(r.next() % 10);
      if (can_pop && (act < 3 || st.size() > 40)) {
        const int n = 1 + int(r.next() % std::min<std::size_t>(st.size(), 4));
        for (int k = 0; k < n; ++k) {
          Frame f = st.back(); st.pop_back();
          if (f.null) pos.unmake_null(f.u); else pos.unmake(f.m, f.u);
          ea.pop(); eb.pop();
        }
      } else {
        const bool in_check = pos.in_check();
        if (act == 9 && !in_check) {
          Frame f; f.null = true; pos.make_null(f.u);
          Evaluator::set_lazy(false); ea.push_null(); Evaluator::set_lazy(true); eb.push_null();
          st.push_back(f);
        } else {
          MoveList l; generate_legal(pos, l);
          if (l.n == 0) { if (st.empty()) break; Frame f = st.back(); st.pop_back(); if (f.null) pos.unmake_null(f.u); else pos.unmake(f.m, f.u); ea.pop(); eb.pop(); continue; }
          Move m = l.m[r.next() % l.n];
          if (net->king_buckets() && pos.piece_on(m.from()) % 6 == KING) ++king_changes;
          Frame f; f.m = m; f.null = false;
          Evaluator::set_lazy(false); ea.push(pos, m); Evaluator::set_lazy(true); eb.push(pos, m);
          pos.make(m, f.u);
          st.push_back(f);
        }
      }
      if (r.next() % 3 == 0) {  // evaluate only at some nodes: exercises chains of unmaterialised plies
        ++evals;
        const int va = ea.evaluate(pos), vb = eb.evaluate(pos);
        CHECK(va == vb, "%s game %d step %d eager %d lazy %d", name, game, step, va, vb);
        CHECK(ea.top_matches_refresh(pos) && eb.top_matches_refresh(pos), "%s accumulator != refresh game %d step %d", name, game, step);
        for (int p = 0; p < 2; ++p) CHECK(std::memcmp(ea.top_acc(p), eb.top_acc(p), std::size_t(net->hidden) * 2) == 0, "acc mismatch p=%d", p);
        if (va != vb) ++mismatches;
      }
    }
  }
  Evaluator::set_lazy(false); Evaluator::set_finny(true);
  std::printf("%-22s evals %ld, king moves %ld, mismatches %ld\n", name, evals, king_changes, mismatches);
}

int main() {
  kernel_identity();
  auto a1 = std::make_shared<nnue::Network>(testutil::make_network(64, 5));
  evaluator_identity(a1, true, "arch1 H64");
  evaluator_identity(make_a2(32, 6, 0), true, "arch2 H32 finny");
  evaluator_identity(make_a2(256, 7, 0), false, "arch2 H256 no-finny");
  evaluator_identity(make_a2(512, 8, 1), true, "arch2 H512 extreme");
  std::printf(g_fail ? "FAILED (%ld)\n" : "OK\n", g_fail);
  return g_fail ? 1 : 0;
}
