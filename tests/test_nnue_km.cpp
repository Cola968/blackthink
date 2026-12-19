// BT-A2 + king mirroring (opt-in header flag bit 1): mapping, format, incremental == refresh across the d/e boundary, scalar == AVX2.
// `test_nnue_km --dump` reads FENs from stdin and prints the sorted active feature indices (mirroring on) for both perspectives, one
// line per FEN, for the Python parity test (tests/test_nnue_km_train.py). Random (untrained) networks only.
#include <algorithm>
#include <cstdio>
#include <iostream>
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

static nnue::Network make_km(int hidden, std::uint64_t seed, std::uint32_t scheme) {
  using namespace nnue;
  testutil::Rng r(seed);
  Network n;
  n.hidden = hidden; n.arch = 2; n.num_features = NUM_FEATURES_KM; n.bucket_scheme = scheme; n.king_mirror = true;
  n.l0w = aligned_array<std::int16_t>(std::size_t(NUM_FEATURES_KM) * hidden);
  n.l0b = aligned_array<std::int16_t>(hidden);
  n.l1w = aligned_array<std::int16_t>(std::size_t(BUCKETS) * 2 * hidden);
  n.l1b = aligned_array<std::int32_t>(BUCKETS);
  for (std::size_t i = 0; i < std::size_t(NUM_FEATURES_KM) * hidden; ++i) n.l0w[i] = std::int16_t(r.range(-120, 120));
  for (int i = 0; i < hidden; ++i) n.l0b[i] = std::int16_t(r.range(-120, 120));
  for (std::size_t i = 0; i < std::size_t(BUCKETS) * 2 * hidden; ++i) n.l1w[i] = std::int16_t(r.range(-90, 90));
  for (int k = 0; k < BUCKETS; ++k) n.l1b[k] = r.range(-3000000, 3000000);
  return n;
}

static void test_mapping() {
  for (int persp = 0; persp < 2; ++persp)
    for (int k = 0; k < 64; ++k) {
      const int o = persp == WHITE ? k : (k ^ 56);
      const auto ks = nnue::king_state(persp, k, true);
      check(ks.bucket == (o >> 4) && ks.bucket < 4 && ks.mirror == ((o & 7) >= 4), "mirror state: rank pair bucket, mirror iff files e-h");
      // the king itself always lands on files a-d of its bucket block
      const int kf = nnue::feature_index_kb(persp, persp == WHITE ? 5 : 11, k, ks) % 64 & 7;
      check(kf < 4, "own king feature on files a-d");
      // default (off) is unchanged
      const auto k0 = nnue::king_state(persp, k);
      check(!k0.mirror && k0.bucket == ((o >> 3) >> 1) * 2 + ((o & 7) >> 2), "default king_state unchanged");
    }
}

static void test_format() {
  for (std::uint32_t scheme : {0u, 1u})
    for (int H : {16, 256, 512}) {
      auto n = make_km(H, 5 + H, scheme);
      auto img = nnue::serialise(n);
      check(img.size() == nnue::HEADER_BYTES + nnue::payload_bytes(H, nnue::NUM_FEATURES_KM), "km file size");
      std::string err;
      auto back = nnue::load_memory(img.data(), img.size(), err);
      check(back != nullptr, "km loads: " + err);
      if (!back) continue;
      check(back->king_mirror && back->arch == 2 && back->num_features == 3072 && back->bucket_scheme == scheme, "km fields");
      check(nnue::serialise(*back) == img, "km round trip");
      auto bad = img;
      bad[44] |= 4;  // unknown flag bit
      check(nnue::load_memory(bad.data(), bad.size(), err) == nullptr, "unknown flag bit rejected");
      bad = img;
      bad[16] = 0x00; bad[17] = 0x18;  // 6144 features with the mirror flag
      check(nnue::load_memory(bad.data(), bad.size(), err) == nullptr, "mirror flag with 6144 features rejected");
    }
}

static void playout(const std::shared_ptr<const nnue::Network>& net, std::uint64_t seed, int games, long& nodes, long& mism, long& simd, long& crossings) {
  testutil::Rng r(seed);
  Evaluator ev;
  ev.set_network(net);
  for (int g = 0; g < games; ++g) {
    Position pos;
    ev.reset(pos);
    std::vector<Undo> und(400);
    for (int ply = 0; ply < 200; ++ply) {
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
      if (a != b) ++simd;
      // prefer king moves so that d<->e crossings are frequent
      Move m = ml.m[r.range(0, ml.n - 1)];
      for (int t = 0; t < 3; ++t) {
        Move c = ml.m[r.range(0, ml.n - 1)];
        if (type_of(pos.piece_on(c.from())) == KING) { m = c; break; }
      }
      if (type_of(pos.piece_on(m.from())) == KING && ((m.from() & 7) >= 4) != ((m.to() & 7) >= 4)) ++crossings;
      ev.push(pos, m);
      pos.make(m, und[ply]);
    }
  }
}

static int dump() {
  std::string line;
  while (std::getline(std::cin, line)) {
    Position pos;
    if (!pos.set_fen(line)) { std::printf("ERR\n"); continue; }
    for (int persp = 0; persp < 2; ++persp) {
      int f[64];
      const int n = nnue::active_features(pos, persp, f, true, true);
      std::sort(f, f + n);
      for (int i = 0; i < n; ++i) std::printf("%d%c", f[i], i + 1 < n ? ' ' : (persp ? '\n' : '|'));
    }
  }
  return 0;
}

int main(int argc, char** argv) {
  if (argc > 1 && std::string(argv[1]) == "--dump") return dump();
  test_mapping();
  test_format();
  for (std::uint32_t scheme : {0u, 1u})
    for (int H : {32, 256}) {
      auto img = nnue::serialise(make_km(H, 77 + H + scheme, scheme));
      std::string err;
      std::shared_ptr<const nnue::Network> net = nnue::load_memory(img.data(), img.size(), err);
      check(net != nullptr, "load " + err);
      if (!net) continue;
      long nodes = 0, mism = 0, simd = 0, cross = 0;
      playout(net, 4321 + H, H == 32 ? 80 : 30, nodes, mism, simd, cross);
      std::printf("H=%d scheme=%u: %ld nodes, %ld d/e king crossings, %ld incremental/refresh mismatches, %ld scalar/avx2 diffs\n", H, scheme, nodes, cross, mism, simd);
      check(mism == 0 && simd == 0 && cross > 0, "incremental == refresh, scalar == AVX2, crossings exercised");
    }
  std::printf(g_fail ? "FAILED (%d)\n" : "OK\n", g_fail);
  return g_fail ? 1 : 0;
}
