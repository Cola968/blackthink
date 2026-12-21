// BT-A3 / N7-A (horizontal king mirroring, feature set 3): format round trip, feature mapping, mirror symmetry of the evaluation,
// incremental == full refresh over random games incl. king crossing the d/e file boundary, scalar == AVX2. Random (untrained) networks only.
#include <algorithm>
#include <cstdio>
#include <cstring>
#include <set>
#include <string>
#include "evaluator.hpp"
#include "movegen.hpp"
#include "nnue.hpp"
#include "nnue_testutil.hpp"
#include "position.hpp"
#include "sha256.hpp"

using namespace bt;
static int g_fail = 0;
static void check(bool ok, const std::string& what) {
  if (!ok) { ++g_fail; std::printf("FAIL: %s\n", what.c_str()); }
}

static nnue::Network make_m(int hidden, std::uint64_t seed, std::uint32_t scheme) {
  using namespace nnue;
  testutil::Rng r(seed);
  Network n;
  n.hidden = hidden; n.arch = 2; n.mirrored = true; n.num_features = NUM_FEATURES_KB; n.bucket_scheme = scheme;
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
      const auto ks = nnue::king_state(persp, k, true);
      const int o = persp == 0 ? k : (k ^ 56);
      const int file = o & 7, f = file >= 4 ? 7 - file : file;
      check(ks.mirror == (file >= 4), "mirror iff king on files e-h");
      check(ks.bucket == ((o >> 3) >> 1) * 2 + (f >> 1), "bucket = rank pair x file pair of the mirrored king");
      buckets.insert(ks.bucket);
      // a king on file x and the mirrored king on file 7-x give the same bucket and the same feature for mirrored pieces
      const int km = (k & ~7) | (7 - (k & 7));
      const auto kz = nnue::king_state(persp, km, true);
      check(kz.bucket == ks.bucket && kz.mirror != ks.mirror, "mirror image king: same bucket, opposite mirror flag");
      for (int pc = 0; pc < 12; ++pc)
        for (int sq = 0; sq < 64; ++sq) {
          const int sqm = (sq & ~7) | (7 - (sq & 7));
          if (nnue::feature_index_kb(persp, pc, sq, ks) != nnue::feature_index_kb(persp, pc, sqm, kz)) { check(false, "mirrored position gives identical features"); pc = 12; break; }
        }
    }
    check(int(buckets.size()) == 8, "all 8 king buckets used");
  }
}

static void test_format() {
  for (std::uint32_t scheme : {0u, 1u}) {
    for (int H : {16, 256, 512, 640, 768, 1024}) {
      auto n = make_m(H, 7 + H, scheme);
      auto img = nnue::serialise(n);
      check(img.size() == nnue::HEADER_BYTES + nnue::payload_bytes(H, nnue::NUM_FEATURES_KB), "v2/fs3 file size");
      check(img[12] == 3, "feature set field = 3");
      std::string err;
      auto back = nnue::load_memory(img.data(), img.size(), err);
      check(back != nullptr, "fs3 loads: " + err);
      if (!back) continue;
      check(back->mirrored && back->arch == 2 && back->bucket_scheme == scheme && back->hidden == H, "fs3 fields round-trip");
      check((H > 512 ? (img[4] == 3 && img[8] == 3) : (img[4] == 2 && img[8] == 2)),
            "wide A3 uses version 3/arch 3; legacy-width A3 remains version 2");
      check(nnue::serialise(*back) == img, "serialise(load(x)) == x");
      if (H > 512) {
        auto legacy = img;
        const std::uint32_t v2 = 2;
        std::memcpy(legacy.data() + 4, &v2, sizeof(v2));
        std::memcpy(legacy.data() + 8, &v2, sizeof(v2));
        Sha256 sum;
        sum.update(legacy.data(), 56);
        sum.update(legacy.data() + 88, 32);
        sum.update(legacy.data() + nnue::HEADER_BYTES, legacy.size() - nnue::HEADER_BYTES);
        const auto digest = sum.finish();
        std::memcpy(legacy.data() + 56, digest.data(), digest.size());
        check(nnue::load_memory(legacy.data(), legacy.size(), err) == nullptr,
              "legacy v2 A3 header cannot claim a wide network");
      }
      auto bad = img; bad[12] = 4;
      check(nnue::load_memory(bad.data(), bad.size(), err) == nullptr, "unknown feature set rejected");
    }
  }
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


static void test_lazy_deferred_chain(const std::shared_ptr<const nnue::Network>& net, std::uint64_t seed, bool finny) {
  Evaluator::set_finny(finny);
  Evaluator eager, lazy;
  eager.set_network(net); lazy.set_network(net);
  lazy.set_lazy_accumulator(true);
  Position pos;
  eager.reset(pos); lazy.reset(pos);
  testutil::Rng r(seed);
  std::vector<Move> moves;
  std::vector<Undo> undos(160);
  long score_diff = 0, acc_diff = 0;
  auto compare = [&] {
    if (eager.evaluate(pos) != lazy.evaluate(pos)) ++score_diff;
    if (!eager.top_matches_refresh(pos) || !lazy.top_matches_refresh(pos)) ++acc_diff;
  };
  for (int ply = 0; ply < 120; ++ply) {
    if (ply % 8 == 0) compare();  // leave up to seven real move deltas unmaterialized
    MoveList ml;
    generate_legal(pos, ml);
    if (ml.n == 0) break;
    if (ply % 13 == 3 && !pos.in_check()) {
      Undo nu;
      eager.push_null(); lazy.push_null(); pos.make_null(nu);
      compare();
      pos.unmake_null(nu); lazy.pop(); eager.pop();
    }
    Move m = ml.m[r.range(0, ml.n - 1)];
    eager.push(pos, m); lazy.push(pos, m);
    pos.make(m, undos[std::size_t(ply)]);
    moves.push_back(m);
  }
  while (!moves.empty()) {
    pos.unmake(moves.back(), undos[moves.size() - 1]);
    eager.pop(); lazy.pop();
    moves.pop_back();
    if (moves.size() % 9 == 0) compare();
  }
  compare();
  check(score_diff == 0, "lazy/eager evaluation equality across deferred chain");
  check(acc_diff == 0, "lazy accumulator equals full refresh across deferred chain");
}


static void test_lazy_long_chain(const std::shared_ptr<const nnue::Network>& net, std::uint64_t seed) {
  Evaluator eager, lazy;
  eager.set_network(net); lazy.set_network(net);
  lazy.set_lazy_accumulator(true);
  Position pos;
  eager.reset(pos); lazy.reset(pos);
  testutil::Rng r(seed);
  std::vector<Move> moves;
  std::vector<Undo> undos(144);
  Evaluator::set_verify(true);
  int plies = 0;
  for (; plies < 128; ++plies) {
    MoveList ml;
    generate_legal(pos, ml);
    if (ml.n == 0) break;
    Move m = ml.m[r.range(0, ml.n - 1)];
    eager.push(pos, m); lazy.push(pos, m);
    pos.make(m, undos[std::size_t(plies)]);
    moves.push_back(m);
  }
  check(plies >= 64, "long lazy-delta chain reaches at least 64 plies");
  const int eager_score = eager.evaluate(pos);
  const int lazy_score = lazy.evaluate(pos);
  check(eager_score == lazy_score && lazy_score == lazy.evaluate(pos),
        "long lazy chain matches eager and repeated evaluation is stable");
  check(eager.top_matches_refresh(pos) && lazy.top_matches_refresh(pos),
        "long lazy chain matches full refresh");
  while (!moves.empty()) {
    pos.unmake(moves.back(), undos[moves.size() - 1]);
    eager.pop(); lazy.pop();
    moves.pop_back();
    if (moves.size() % 16 == 0)
      check(eager.evaluate(pos) == lazy.evaluate(pos) &&
                eager.top_matches_refresh(pos) && lazy.top_matches_refresh(pos),
            "long lazy chain unwind matches eager and full refresh");
  }
  Evaluator::set_verify(false);
  check(Evaluator::verify_mismatches() == 0, "DiagVerifyAcc reports no lazy-chain mismatches");
}

static void test_lazy_special_moves(const std::shared_ptr<const nnue::Network>& net) {
  const std::pair<const char*, const char*> cases[] = {
      {"r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1g1"},
      {"r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1c1"},
      {"r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1", "e8g8"},
      {"r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1", "e8c8"},
      {"4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1", "e5d6"},
      {"4k3/P7/8/8/8/8/8/4K3 w - - 0 1", "a7a8q"},
      {"4k3/P7/8/8/8/8/8/4K3 w - - 0 1", "a7a8r"},
      {"4k3/P7/8/8/8/8/8/4K3 w - - 0 1", "a7a8b"},
      {"4k3/P7/8/8/8/8/8/4K3 w - - 0 1", "a7a8n"},
  };
  for (const auto& test : cases) {
    Position pos;
    check(pos.set_fen(test.first), std::string("special-move FEN parses: ") + test.second);
    if (!pos.set_fen(test.first)) continue;
    Evaluator eager, lazy;
    eager.set_network(net); lazy.set_network(net); lazy.set_lazy_accumulator(true);
    eager.reset(pos); lazy.reset(pos);
    MoveList ml; generate_legal(pos, ml);
    Move selected;
    for (int i = 0; i < ml.n; ++i) if (ml.m[i].str() == test.second) selected = ml.m[i];
    check(selected.v != 0, std::string("special move is legal: ") + test.second);
    if (!selected.v) continue;
    Undo undo;
    eager.push(pos, selected); lazy.push(pos, selected); pos.make(selected, undo);
    check(eager.evaluate(pos) == lazy.evaluate(pos), std::string("lazy/eager special-move eval: ") + test.second);
    check(eager.top_matches_refresh(pos) && lazy.top_matches_refresh(pos),
          std::string("special-move accumulator refresh: ") + test.second);
    pos.unmake(selected, undo); eager.pop(); lazy.pop();
    check(eager.top_matches_refresh(pos) && lazy.top_matches_refresh(pos),
          std::string("special-move unmake refresh: ") + test.second);
  }
}
static void test_h1024_lane_bound() {
  auto net = make_m(1024, 123, 0);
  std::vector<std::int16_t> acc(std::size_t(net.hidden), std::int16_t(255));
  for (const int sign : {-128, 128}) {
    std::fill_n(net.l1w.get(), std::size_t(8) * 2 * net.hidden, std::int16_t(sign));
    for (int bucket = 0; bucket < 8; ++bucket) {
      const int scalar = nnue::evaluate_scalar(net, acc.data(), acc.data(), bucket);
      if (nnue::avx2_supported()) {
        const int avx2 = nnue::evaluate_avx2(net, acc.data(), acc.data(), bucket);
        check(scalar == avx2, "H1024 max-magnitude AVX2 lane bound equals scalar");
      }
    }
  }
}

static std::string hmirror_fen(const std::string& fen) {   // board only; castling/ep dropped (the evaluation does not use them)
  const std::string board = fen.substr(0, fen.find(' ')), stm = fen.substr(fen.find(' ') + 1, 1);
  std::string out, row;
  for (std::size_t k = 0; k <= board.size(); ++k) {
    if (k == board.size() || board[k] == '/') { out += std::string(row.rbegin(), row.rend()); if (k != board.size()) out += '/'; row.clear(); }
    else row += board[k];
  }
  return out + " " + stm + " - - 0 1";
}
static void test_symmetry(const std::shared_ptr<const nnue::Network>& net) {
  testutil::Rng r(77); long cmp = 0, bad = 0;
  Evaluator ea, eb; ea.set_network(net); eb.set_network(net);
  for (int g = 0; g < 40; ++g) {
    Position pos; std::vector<Undo> und(300);
    for (int ply = 0; ply < 150; ++ply) {
      MoveList ml; generate_legal(pos, ml); if (ml.n == 0) break;
      Position pm; if (!pm.set_fen(hmirror_fen(pos.fen()))) { check(false, "mirror fen parses"); return; }
      ea.reset(pos); eb.reset(pm); ++cmp;
      if (ea.evaluate(pos) != eb.evaluate(pm)) ++bad;
      Move m = ml.m[r.range(0, ml.n - 1)]; pos.make(m, und[ply]);
    }
  }
  std::printf("symmetry: %ld positions, %ld mirror differences\n", cmp, bad);
  check(bad == 0, "evaluation(position) == evaluation(horizontally mirrored position)");
}

int main() {
  test_mapping();
  test_h1024_lane_bound();
  test_format();
  for (std::uint32_t scheme : {0u, 1u}) {
    for (int H : {32, 256, 512, 640, 768, 1024}) {
      auto img = nnue::serialise(make_m(H, 99 + H + scheme, scheme));
      std::string err;
      std::shared_ptr<const nnue::Network> net = nnue::load_memory(img.data(), img.size(), err);
      check(net != nullptr, "load " + err);
      if (!net) continue;
      long nodes = 0, mism = 0, simd_diff = 0;
      playout(net, 1234 + H, H == 32 ? 60 : (H == 256 ? 25 : 1), nodes, mism, simd_diff);
      check(nnue::simd_enabled(), "SIMD test restores enabled state");
      test_lazy_deferred_chain(net, 5000 + H + scheme, true);
      test_lazy_deferred_chain(net, 6000 + H + scheme, false);
      test_lazy_long_chain(net, 7000 + H + scheme);
      test_lazy_special_moves(net);
      std::printf("H=%d scheme=%u: %ld nodes, %ld incremental/refresh mismatches, %ld scalar/avx2 differences, finny\n", H, scheme, nodes, mism, simd_diff);
      check(mism == 0, "incremental accumulators equal full refresh");
      check(simd_diff == 0, "scalar == AVX2");
      if (H == 32) test_symmetry(net);
    }
  }
  std::printf(g_fail ? "FAILED (%d)\n" : "OK\n", g_fail);
  return g_fail ? 1 : 0;
}
