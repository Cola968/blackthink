// BT-A3 / N7-A (horizontal king mirroring, feature set 3): format round trip, feature mapping, mirror symmetry of the evaluation,
// incremental == full refresh over random games incl. king crossing the d/e file boundary, scalar == AVX2. Random (untrained) networks only.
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
    for (int H : {16, 256, 512}) {
      auto n = make_m(H, 7 + H, scheme);
      auto img = nnue::serialise(n);
      check(img.size() == nnue::HEADER_BYTES + nnue::payload_bytes(H, nnue::NUM_FEATURES_KB), "v2/fs3 file size");
      check(img[12] == 3, "feature set field = 3");
      std::string err;
      auto back = nnue::load_memory(img.data(), img.size(), err);
      check(back != nullptr, "fs3 loads: " + err);
      if (!back) continue;
      check(back->mirrored && back->arch == 2 && back->bucket_scheme == scheme && back->hidden == H, "fs3 fields round-trip");
      check(nnue::serialise(*back) == img, "serialise(load(x)) == x");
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

static std::string hmirror_fen(const std::string& fen) {   // board only; castling/ep dropped (the evaluation does not use them)
  const std::string board = fen.substr(0, fen.find(' ')), stm = fen.substr(fen.find(' ') + 1, 1);
  std::string out, row;
  for (std::size_t k = 0; k <= board.size(); ++k) {
    if (k == board.size() || board[k] == '/') { out += std::string(row.rbegin(), row.rend()); if (k != board.size()) out += '/'; row.clear(); }
    else row += board[k];
  }
  return out + " " + stm + " - - 0 1";
}
// Targeted BT-A3 push regression: same-slot moves must remain incremental; any bucket OR mirror-slot change must refresh.
static void test_incremental_edges() {
  auto net = std::make_shared<const nnue::Network>(make_m(16, 0xA3, 0));
  struct Case { const char* name; const char* fen; bool require_slot_crossing; bool require_special_move; };
  const Case cases[] = {
      {"white d/e mirror boundary", "4k3/8/8/8/8/8/8/4K3 w - - 0 1", true, false},
      {"black d/e mirror boundary", "4k3/8/8/8/8/8/8/4K3 b - - 0 1", true, false},
      {"queenside castle crosses mirror slot", "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", true, true},
      {"promotion feature update", "4k3/P7/8/8/8/8/8/4K3 w - - 0 1", false, true},
      {"en-passant feature update", "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1", false, true},
      {"occupied mirrored feature update", "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", false, false},
  };
  for (const auto& c : cases) {
    Position pos;
    const bool parsed = pos.set_fen(c.fen);
    check(parsed, std::string("BT-A3 regression FEN parses: ") + c.name);
    if (!parsed) continue;
    Evaluator ev;
    ev.set_network(net);
    ev.reset(pos);
    const std::string root = pos.fen();
    MoveList moves;
    generate_legal(pos, moves);
    bool ok = true, saw_crossing = false, saw_special = false;
    for (Move m : moves) {
      const bool king_moved = pos.piece_on(m.from()) == make_piece(pos.side, KING);
      const int old_slot = nnue::king_state(pos.side, pos.king_sq(pos.side), net->mirrored).slot();
      const int new_slot = nnue::king_state(pos.side, m.to(), net->mirrored).slot();
      const long before_refreshes = ev.refreshes();
      Undo u;
      ev.push(pos, m);
      pos.make(m, u);
      const long expected_refresh = king_moved && old_slot != new_slot ? 1 : 0;
      if (expected_refresh) saw_crossing = true;
      if (m.is_promo() || m.flags() == EP_CAPTURE || m.flags() == KING_CASTLE || m.flags() == QUEEN_CASTLE) saw_special = true;
      if (ev.refreshes() - before_refreshes != expected_refresh || !ev.top_matches_refresh(pos)) ok = false;
      pos.unmake(m, u);
      ev.pop();
    }
    check(ok && (!c.require_slot_crossing || saw_crossing) && (!c.require_special_move || saw_special),
          std::string("BT-A3 incremental parity and expected bucket/special paths: ") + c.name);
    check(pos.fen() == root && ev.depth() == 0, std::string("BT-A3 make/unmake restores root: ") + c.name);
  }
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
  test_format();
  test_incremental_edges();
  for (std::uint32_t scheme : {0u, 1u}) {
    for (int H : {32, 256}) {
      auto img = nnue::serialise(make_m(H, 99 + H + scheme, scheme));
      std::string err;
      std::shared_ptr<const nnue::Network> net = nnue::load_memory(img.data(), img.size(), err);
      check(net != nullptr, "load " + err);
      if (!net) continue;
      long nodes = 0, mism = 0, simd_diff = 0;
      playout(net, 1234 + H, H == 32 ? 60 : 25, nodes, mism, simd_diff);
      std::printf("H=%d scheme=%u: %ld nodes, %ld incremental/refresh mismatches, %ld scalar/avx2 differences, finny\n", H, scheme, nodes, mism, simd_diff);
      check(mism == 0, "incremental accumulators equal full refresh");
      check(simd_diff == 0, "scalar == AVX2");
      if (H == 32) test_symmetry(net);
    }
  }
  std::printf(g_fail ? "FAILED (%d)\n" : "OK\n", g_fail);
  return g_fail ? 1 : 0;
}
