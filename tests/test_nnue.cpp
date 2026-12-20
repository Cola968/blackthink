// NNUE gates (docs/V0.5/CONTRACT.md section 6): SHA-256, file format and corruption handling, incremental == refresh,
// scalar == AVX2, UCI behaviour of EvalFile. The networks are random and untrained.
#include <algorithm>
#include <cstdio>
#include <cstring>
#include <sstream>
#include <string>
#include <vector>
#include "evaluator.hpp"
#include "eval.hpp"
#include "movegen.hpp"
#include "search.hpp"
#include "nnue_testutil.hpp"
#include "sha256.hpp"
#include "uci.hpp"
using namespace bt;
using namespace bt::testutil;

static int fails = 0;
static void check(bool ok, const std::string& what) {
  if (!ok) { std::printf("FAIL %s\n", what.c_str()); ++fails; } else std::printf("ok   %s\n", what.c_str());
}
static std::string hex(const std::array<std::uint8_t, 32>& h) {
  char b[3]; std::string s;
  for (auto c : h) { std::snprintf(b, 3, "%02x", c); s += b; }
  return s;
}
static std::shared_ptr<const nnue::Network> load(const std::vector<std::uint8_t>& img, std::string& err) {
  return nnue::load_memory(img.data(), img.size(), err);
}
static void fix_checksum(std::vector<std::uint8_t>& img) {  // recompute the header checksum after a deliberate edit
  Sha256 s;
  s.update(img.data(), 56);
  s.update(img.data() + 88, 32);
  s.update(img.data() + 128, img.size() - 128);
  auto h = s.finish();
  std::memcpy(&img[56], h.data(), 32);
}

static void test_sha() {
  check(hex(Sha256::hash("", 0)) == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855", "sha256 empty");
  check(hex(Sha256::hash("abc", 3)) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad", "sha256 abc");
  const char* m = "abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq";
  check(hex(Sha256::hash(m, std::strlen(m))) == "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1", "sha256 two-block message");
  std::string million(1000000, 'a');
  Sha256 s;  // incremental in odd chunk sizes
  for (std::size_t i = 0; i < million.size(); i += 777) s.update(million.data() + i, std::min<std::size_t>(777, million.size() - i));
  check(hex(s.finish()) == "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0", "sha256 one million 'a' (chunked)");
}

static void test_format() {
  for (int H : {16, 128, 512}) {
    auto n = make_network(H, 7 + H);
    auto img = nnue::serialise(n);
    std::string err;
    auto ld = load(img, err);
    check(ld && err.empty(), "valid net loads (H=" + std::to_string(H) + ")");
    if (ld) {
      check(img.size() == nnue::HEADER_BYTES + nnue::payload_bytes(H), "file size = 128 + 1570*H + 32 (H=" + std::to_string(H) + ")");
      bool same = ld->hidden == H && !std::memcmp(ld->l0w.get(), n.l0w.get(), std::size_t(768) * H * 2) &&
                  !std::memcmp(ld->l0b.get(), n.l0b.get(), std::size_t(H) * 2) &&
                  !std::memcmp(ld->l1w.get(), n.l1w.get(), std::size_t(8) * 2 * H * 2) && !std::memcmp(ld->l1b.get(), n.l1b.get(), 32) &&
                  ld->provenance == n.provenance;
      check(same, "round trip is exact (H=" + std::to_string(H) + ")");
    }
  }
  // maximum-magnitude network must be accepted (bounds are exactly the contract's)
  { auto img = nnue::serialise(make_network(512, 3, 1)); std::string e; check(load(img, e) != nullptr, "contract-maximum network accepted: " + e); }

  auto base = nnue::serialise(make_network(16, 11));
  std::string err;
  // every truncation length, and extension
  bool all_rej = true;
  for (std::size_t len = 0; len < base.size(); ++len) {
    std::vector<std::uint8_t> t(base.begin(), base.begin() + len);
    if (nnue::load_memory(t.data(), t.size(), err)) { all_rej = false; std::printf("accepted truncated length %zu\n", len); break; }
  }
  check(all_rej, "every truncation of a valid file is rejected");
  { auto t = base; t.push_back(0); check(!load(t, err), "file with trailing byte rejected"); }
  check(nnue::load_memory(nullptr, 0, err) == nullptr, "null/empty input rejected");
  // single bit flips: every header byte, and 3000 random payload bits
  bool flips_ok = true;
  for (std::size_t i = 0; i < 128 && flips_ok; ++i)
    for (int b = 0; b < 8; ++b) {
      auto t = base; t[i] ^= std::uint8_t(1 << b);
      if (load(t, err)) { flips_ok = false; std::printf("accepted flip at header byte %zu bit %d\n", i, b); break; }
    }
  Rng r(99);
  for (int k = 0; k < 3000 && flips_ok; ++k) {
    auto t = base; std::size_t i = 128 + r.next() % (base.size() - 128); t[i] ^= std::uint8_t(1 << (r.next() % 8));
    if (load(t, err)) { flips_ok = false; std::printf("accepted payload flip at %zu\n", i); }
  }
  check(flips_ok, "all single-bit corruptions (every header bit, 3000 payload bits) are rejected");
  // random garbage never accepted, never crashes
  bool garbage_ok = true;
  for (int k = 0; k < 200; ++k) {
    std::vector<std::uint8_t> t(std::size_t(r.range(0, 5000)));
    for (auto& c : t) c = std::uint8_t(r.next());
    if (t.size() >= 4 && k % 2) std::memcpy(t.data(), "BTNN", 4);
    if (load(t, err)) garbage_ok = false;
  }
  check(garbage_ok, "random byte strings are rejected");
  // semantic rejections with a *valid* checksum (so they test the checks, not the hash)
  auto sem = [&](const char* name, auto edit) {
    auto t = base; edit(t); fix_checksum(t);
    std::string e; bool rejected = !load(t, e);
    check(rejected, std::string("rejected: ") + name + (rejected ? "  [" + e + "]" : ""));
  };
  sem("wrong version", [](auto& t) { t[4] = 2; });
  sem("wrong arch id", [](auto& t) { t[8] = 9; });
  sem("wrong feature set", [](auto& t) { t[12] = 9; });
  sem("wrong feature count", [](auto& t) { t[16] = 0; t[17] = 4; });
  sem("hidden not multiple of 16", [](auto& t) { t[20] = 24; });
  sem("hidden 0", [](auto& t) { t[20] = 0; });
  sem("hidden 528 (> 512)", [](auto& t) { t[20] = 0x10; t[21] = 0x02; });
  sem("wrong bucket count", [](auto& t) { t[24] = 4; });
  sem("wrong activation", [](auto& t) { t[28] = 2; });
  sem("wrong QA", [](auto& t) { t[32] = 127; });
  sem("wrong QB", [](auto& t) { t[36] = 32; });
  sem("wrong SCALE", [](auto& t) { t[40] = 100; });
  sem("flags set", [](auto& t) { t[44] = 1; });
  sem("payload size field wrong", [](auto& t) { t[48] ^= 1; });
  sem("reserved bytes non-zero", [](auto& t) { t[127] = 1; });
  // payload bound violations (these also have a valid checksum)
  const int H = 16;
  sem("l0 weight too large (accumulator bound)", [&](auto& t) { std::int16_t v = 900; std::memcpy(&t[128], &v, 2); });
  sem("l0 bias + 40*max above int16", [&](auto& t) { std::int16_t v = 600, b = 32000; std::memcpy(&t[128], &v, 2); std::memcpy(&t[128 + std::size_t(768) * H * 2], &b, 2); });
  sem("l1 weight 129", [&](auto& t) { std::int16_t v = 129; std::memcpy(&t[128 + (std::size_t(768) * H + H) * 2], &v, 2); });
  sem("l1 weight -32768", [&](auto& t) { std::int16_t v = -32768; std::memcpy(&t[128 + (std::size_t(768) * H + H) * 2 + 6], &v, 2); });
  // files on disk
  { std::string e; check(nnue::load_file("/nonexistent/net.bin", e) == nullptr && !e.empty(), "missing file rejected with a message"); }
}

// ---- incremental == refresh over perft trees, incl. castling / en passant / promotions, with and without SIMD ----
static std::uint64_t walk(Position& pos, Evaluator& ev, const nnue::Network& net, int depth, std::uint64_t& mismatches,
                          std::uint64_t& eval_checked, std::uint64_t& simd_diff) {
  if (!ev.top_matches_refresh(pos)) ++mismatches;
  {  // scalar vs AVX2 evaluation of the same accumulators
    const int stm = pos.side;
    int a = nnue::evaluate_scalar(net, ev.top_acc(stm), ev.top_acc(stm ^ 1), nnue::output_bucket(pos));
    int b = nnue::avx2_supported() ? nnue::evaluate_avx2(net, ev.top_acc(stm), ev.top_acc(stm ^ 1), nnue::output_bucket(pos)) : a;
    if (a != b) ++simd_diff;
    ++eval_checked;
  }
  if (depth == 0) return 1;
  MoveList l;
  generate_legal(pos, l);
  std::uint64_t n = 0;
  for (Move m : l) {
    Undo u;
    ev.push(pos, m);
    pos.make(m, u);
    n += walk(pos, ev, net, depth - 1, mismatches, eval_checked, simd_diff);
    pos.unmake(m, u);
    ev.pop();
  }
  if (depth >= 2 && !pos.in_check()) {  // null move (as used by the search): accumulators are copied, side flips
    Undo u;
    ev.push_null();
    pos.make_null(u);
    n += walk(pos, ev, net, depth - 2, mismatches, eval_checked, simd_diff);
    pos.unmake_null(u);
    ev.pop();
  }
  return n;
}

static void test_incremental() {
  struct Fen { const char* name; const char* fen; int depth; };
  const Fen fens[] = {
      {"startpos", Position::START_FEN, 4},
      {"kiwipete (castling, ep, pins)", "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 3},
      {"pos3 (en passant)", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 4},
      {"pos4 (promotions, castling)", "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", 3},
      {"pos4 mirrored (black to move)", "r2q1rk1/pP1p2pp/Q4n2/bbp1p3/Np6/1B3NBn/pPPP1PPP/R3K2R b KQ - 0 1", 3},
      {"pos5 (capture promotions)", "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", 3},
      {"pos6", "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10", 3},
      {"black castles + ep for black", "r3k2r/8/8/8/3pP3/8/8/R3K2R b KQkq e3 0 1", 4},
  };
  for (int H : {16, 128}) {
    auto net = std::make_shared<nnue::Network>(make_network(H, 1234 + H));
    for (bool simd : {true, false}) {
      nnue::set_simd_enabled(simd);
      std::uint64_t mism = 0, checked = 0, sd = 0, nodes = 0;
      for (const auto& f : fens) {
        Position p;
        if (!p.set_fen(f.fen)) { check(false, std::string("bad fen ") + f.name); continue; }
        Evaluator ev;
        ev.set_network(net);
        ev.reset(p);
        std::string before = p.fen();
        nodes += walk(p, ev, *net, f.depth, mism, checked, sd);
        if (p.fen() != before || ev.depth() != 0) { mism++; }
      }
      check(mism == 0 && sd == 0, "incremental == refresh and scalar == AVX2 on perft trees (H=" + std::to_string(H) +
                                      ", simd " + (simd ? "on" : "off") + ", " + std::to_string(checked) + " nodes checked, " +
                                      std::to_string(mism) + " mismatches, " + std::to_string(sd) + " simd differences)");
    }
  }
  nnue::set_simd_enabled(true);
  // random playouts
  {
    auto net = std::make_shared<nnue::Network>(make_network(64, 77));
    Rng r(5);
    std::uint64_t mism = 0, plies = 0;
    for (int g = 0; g < 300; ++g) {
      Position p; Evaluator ev; ev.set_network(net); ev.reset(p);
      std::vector<std::pair<Move, Undo>> stack;
      for (int ply = 0; ply < 160; ++ply) {
        MoveList l; generate_legal(p, l);
        if (l.n == 0 || p.insufficient_material()) break;
        Move m = l.m[r.next() % l.n];
        Undo u; ev.push(p, m); p.make(m, u); stack.push_back({m, u}); ++plies;
        if (!ev.top_matches_refresh(p)) ++mism;
      }
      while (!stack.empty()) { p.unmake(stack.back().first, stack.back().second); ev.pop(); stack.pop_back(); }
      if (!ev.top_matches_refresh(p)) ++mism;
    }
    check(mism == 0, "random playouts: incremental == refresh (" + std::to_string(plies) + " plies, " + std::to_string(mism) + " mismatches)");
  }
}

// BT-A2 regression: the king-bucket path must keep incremental accumulators equal to a full refresh.
// This also verifies that only a king move crossing a bucket needs a Finny refresh.
static std::shared_ptr<nnue::Network> make_king_bucket_test_network(int H, std::uint64_t seed) {
  auto net = std::make_shared<nnue::Network>(make_network(H, seed));
  net->arch = 2;
  net->num_features = nnue::NUM_FEATURES_KB;
  net->l0w = nnue::aligned_array<std::int16_t>(std::size_t(nnue::NUM_FEATURES_KB) * H);
  Rng r(seed ^ 0xA2A2A2A2ULL);
  for (std::size_t i = 0; i < std::size_t(nnue::NUM_FEATURES_KB) * H; ++i)
    net->l0w[i] = std::int16_t(r.range(-120, 120));
  return net;
}

static void test_king_bucket_incremental() {
  auto net = make_king_bucket_test_network(16, 0xA2);
  struct Case { const char* name; const char* fen; int depth; };
  const Case cases[] = {
      {"white king bucket edge", "4k3/8/8/8/8/8/8/4K3 w - - 0 1", 3},
      {"black king bucket edge", "4k3/8/8/8/8/8/8/4K3 b - - 0 1", 3},
      {"queenside castle crosses bucket", "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", 2},
      {"promotion updates king-bucket features", "4k3/P7/8/8/8/8/8/4K3 w - - 0 1", 2},
      {"en passant updates king-bucket features", "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1", 2},
      {"occupied king-bucket updates", "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 2},
  };
  std::uint64_t mismatches = 0, eval_checked = 0, simd_diff = 0;
  for (const auto& c : cases) {
    Position p;
    check(p.set_fen(c.fen), std::string("BT-A2 test FEN parses: ") + c.name);
    // The FEN was checked above; build this root state's accumulator once.
    Evaluator ev;
    ev.set_network(net);
    ev.reset(p);
    MoveList moves;
    generate_legal(p, moves);
    bool branch_ok = true;
    for (Move m : moves) {
      const bool king_moved = p.piece_on(m.from()) == make_piece(p.side, KING);
      const int old_ks = nnue::king_state(p.side, p.king_sq(p.side)).slot();
      const int new_ks = nnue::king_state(p.side, m.to()).slot();
      const long old_refreshes = ev.refreshes();
      Undo u;
      ev.push(p, m);
      p.make(m, u);
      const long expected_refreshes = king_moved && old_ks != new_ks ? 1 : 0;
      if (ev.refreshes() - old_refreshes != expected_refreshes || !ev.top_matches_refresh(p)) branch_ok = false;
      p.unmake(m, u);
      ev.pop();
    }
    check(branch_ok, std::string("BT-A2 accumulator matches refresh and refreshes only across king buckets: ") + c.name);
    const std::string root_fen = p.fen();
    walk(p, ev, *net, c.depth, mismatches, eval_checked, simd_diff);
    check(p.fen() == root_fen && ev.depth() == 0, std::string("BT-A2 make/unmake restores root and accumulator depth: ") + c.name);
  }
  check(mismatches == 0 && simd_diff == 0,
        "BT-A2 incremental == full refresh across king-bucket edges (" + std::to_string(eval_checked) + " positions, " +
        std::to_string(mismatches) + " mismatches, " + std::to_string(simd_diff) + " SIMD differences)");
}

static void test_kernels() {
  if (!nnue::avx2_supported()) { std::printf("skip AVX2 kernel tests: not supported on this CPU\n"); return; }
  // random accumulators (full int16 range, also beyond the clamp) against random nets, incl. contract-maximum nets
  bool ok = true; std::uint64_t cases = 0;
  Rng r(2024);
  for (int mode : {0, 1})
    for (int H : {16, 48, 128, 512}) {
      auto net = make_network(H, 31 + H + mode, mode);
      std::vector<std::int16_t> a(H), b(H);
      for (int k = 0; k < 400; ++k) {
        for (int i = 0; i < H; ++i) {
          int kind = int(r.next() % 4);
          a[i] = std::int16_t(kind == 0 ? r.range(-32768, 32767) : kind == 1 ? 255 : kind == 2 ? r.range(-300, 600) : 0);
          b[i] = std::int16_t(kind == 0 ? 255 : r.range(-32768, 32767));
        }
        int bucket = int(r.next() % 8);
        if (nnue::evaluate_scalar(net, a.data(), b.data(), bucket) != nnue::evaluate_avx2(net, a.data(), b.data(), bucket)) ok = false;
        ++cases;
      }
    }
  check(ok, "evaluate: scalar == AVX2 on " + std::to_string(cases) + " random accumulator pairs (H up to 512, incl. maximum-magnitude nets)");
  // maximum-magnitude saturation: all clamps at QA, all weights 128 -> exceeds int32 as a whole, must still be exact (int64 reduction)
  {
    auto net = make_network(512, 5, 1);
    std::vector<std::int16_t> a(512, 255);
    int s = nnue::evaluate_scalar(net, a.data(), a.data(), 3), v = nnue::evaluate_avx2(net, a.data(), a.data(), 3);
    check(s == v, "saturated worst case: scalar == AVX2 (" + std::to_string(s) + ")");
  }
  // refresh / update kernels
  bool ku = true;
  for (int H : {16, 64, 512}) {
    auto net = make_network(H, 400 + H);
    std::vector<std::int16_t> p(H), c1(H), c2(H);
    for (int k = 0; k < 300; ++k) {
      for (int i = 0; i < H; ++i) p[i] = std::int16_t(r.range(-32768, 32767));  // wrap-around must also agree
      nnue::FeatureDelta d; d.n_sub = int(r.next() % 3); d.n_add = int(r.next() % 3);
      for (int j = 0; j < 2; ++j) { d.sub[j] = r.range(0, 767); d.add[j] = r.range(0, 767); }
      nnue::update_scalar(net, c1.data(), p.data(), d); nnue::update_avx2(net, c2.data(), p.data(), d);
      if (c1 != c2) ku = false;
      int f[32], n = r.range(0, 32);
      for (int j = 0; j < n; ++j) f[j] = r.range(0, 767);
      nnue::refresh_scalar(net, c1.data(), f, n); nnue::refresh_avx2(net, c2.data(), f, n);
      if (c1 != c2) ku = false;
    }
  }
  check(ku, "update/refresh kernels: scalar == AVX2 incl. int16 wrap-around");
}

static void test_features() {
  // formula of CONTRACT.md section 1 on hand-picked cases (independent of the implementation by explicit numbers)
  check(nnue::feature_index(WHITE, make_piece(WHITE, PAWN), 8) == 8, "white pawn a2 seen by white = 8");
  check(nnue::feature_index(WHITE, make_piece(BLACK, PAWN), 8) == 384 + 8, "black pawn a2 seen by white = 392");
  check(nnue::feature_index(BLACK, make_piece(BLACK, PAWN), 48) == 8, "black pawn a7 seen by black = 8 (mirrored)");
  check(nnue::feature_index(BLACK, make_piece(WHITE, KING), 4) == 384 + 5 * 64 + 60, "white king e1 seen by black = 384+320+60");
  check(nnue::feature_index(WHITE, make_piece(WHITE, KING), 63) == 5 * 64 + 63, "white king h8 seen by white = 383");
  Position p;
  int f[64];
  check(nnue::active_features(p, WHITE, f) == 32 && nnue::active_features(p, BLACK, f) == 32, "32 active features at the start");
  check(nnue::output_bucket(p) == 7, "start position uses bucket 7");
  Position k; k.set_fen("4k3/8/8/8/8/8/8/4K3 w - - 0 1");
  check(nnue::output_bucket(k) == 0, "two kings use bucket 0");
  Position q; q.set_fen("4k3/8/8/8/8/8/8/R3K2R w - - 0 1");
  check(nnue::output_bucket(q) == 0, "four pieces use bucket (4-2)/4 = 0");
  Position q6; q6.set_fen("4k3/8/8/8/8/8/PPPP4/R3K2R w - - 0 1");  // 8 pieces
  check(nnue::output_bucket(q6) == 1, "eight pieces use bucket (8-2)/4 = 1");
}

// ---- UCI behaviour ----
static std::string run_uci(std::vector<std::string> cmds) {
  std::ostringstream out;
  Uci u(out);
  for (auto& c : cmds) u.command(c);
  u.wait();
  return out.str();
}

static void test_uci(const std::string& dir) {
  auto good = nnue::serialise(make_network(32, 21));
  std::string path = dir + "/good.bnn", bad = dir + "/bad.bnn";
  { std::FILE* f = std::fopen(path.c_str(), "wb"); std::fwrite(good.data(), 1, good.size(), f); std::fclose(f); }
  auto badimg = good; badimg[good.size() / 2] ^= 0x10;
  { std::FILE* f = std::fopen(bad.c_str(), "wb"); std::fwrite(badimg.data(), 1, badimg.size(), f); std::fclose(f); }
  std::string o = run_uci({"uci"});
  check(o.find("option name EvalFile type string") != std::string::npos, "uci lists the EvalFile option");
  o = run_uci({"setoption name EvalFile value " + dir + "/does-not-exist.bnn", "position startpos", "go depth 4"});
  check(o.find("EvalFile rejected") != std::string::npos && o.find("bestmove") != std::string::npos, "missing EvalFile: message, still plays (classical)");
  o = run_uci({"setoption name EvalFile value " + bad, "eval"});
  check(o.find("EvalFile rejected") != std::string::npos && o.find("classical") != std::string::npos, "corrupt EvalFile rejected, classical evaluation stays");
  o = run_uci({"setoption name EvalFile value " + path, "position startpos moves e2e4 e7e5", "eval", "go depth 6"});
  check(o.find("EvalFile loaded") != std::string::npos && o.find("NNUE") != std::string::npos && o.find("bestmove") != std::string::npos,
        "valid EvalFile: NNUE evaluation used, search runs");
  // switching back to classical is exact: same eval as a fresh engine
  std::string a = run_uci({"position startpos moves e2e4 e7e5", "eval"});
  std::string b = run_uci({"setoption name EvalFile value " + path, "setoption name EvalFile value <empty>", "position startpos moves e2e4 e7e5", "eval"});
  auto last = [](const std::string& s) { auto p = s.rfind("info string eval"); return s.substr(p, s.find('\n', p) - p); };
  check(last(a) == last(b), "EvalFile <empty> restores the classical evaluation exactly");
  // Old TT scores and learned correction history must not cross evaluator changes.
  auto waited = [](const std::vector<std::string>& cmds) {
    std::ostringstream stream;
    Uci u(stream);
    for (const auto& cmd : cmds) {
      u.command(cmd);
      if (cmd.rfind("go ", 0) == 0) u.wait();
    }
    return stream.str();
  };
  auto signature = [](const std::string& output) {
    auto sc = output.rfind(" score "), bm = output.rfind("bestmove ");
    if (sc == std::string::npos || bm == std::string::npos) return std::string{};
    return output.substr(sc, output.find(" nodes ", sc) - sc) + " " +
           output.substr(bm, output.find('\n', bm) - bm);
  };
  const std::string load_net = "setoption name EvalFile value " + path;
  const std::string unload_net = "setoption name EvalFile value <empty>";
  const std::string hybrid = "setoption name EvalMode value hybrid";
  auto fresh_nnue = signature(waited({load_net, "position startpos", "go depth 1"}));
  auto fresh_classical = signature(waited({"position startpos", "go depth 1"}));
  auto fresh_hybrid = signature(waited({load_net, hybrid, "position startpos", "go depth 1"}));
  check(!fresh_nnue.empty() && fresh_nnue == signature(waited(
      {"position startpos", "go depth 5", load_net, "go depth 1"})),
      "EvalFile load invalidates old classical search scores");
  check(!fresh_classical.empty() && fresh_classical == signature(waited(
      {load_net, "position startpos", "go depth 5", unload_net, "go depth 1"})),
      "EvalFile unload invalidates old NNUE search scores");
  check(!fresh_hybrid.empty() && fresh_hybrid == signature(waited(
      {load_net, "position startpos", "go depth 5", hybrid, "go depth 1"})),
      "EvalMode change invalidates old evaluator search scores");
  for (const auto& rejected : {bad, dir + "/does-not-exist.bnn"}) {
    const auto output = waited({load_net, "position startpos", "go depth 5",
                                "setoption name EvalFile value " + rejected, "go depth 1"});
    check(output.find("EvalFile rejected") != std::string::npos &&
          !fresh_classical.empty() && fresh_classical == signature(output),
          "rejected EvalFile invalidates prior NNUE search scores: " + rejected);
  }
  // searches at fixed depth with a net are deterministic (same nodes twice) and legal
  std::string x = run_uci({"setoption name EvalFile value " + path, "position startpos", "go depth 7"});
  std::string y = run_uci({"setoption name EvalFile value " + path, "position startpos", "go depth 7"});
  auto nodes = [](const std::string& s) { auto p = s.rfind(" nodes "); return s.substr(p, s.find(' ', p + 7) - p); };
  check(nodes(x) == nodes(y) && x.find("bestmove") != std::string::npos, "NNUE search is deterministic at fixed depth");
}

static void test_node_limit_robustness() {
  // Before the fix a node limit could cut the depth-1 iteration: no info line, unsearched fallback move (PIPELINE-REVIEW.md item 10).
  std::string o = run_uci({"position fen r2q2kr/pppbn1b1/2n2p2/3pp1pp/PP1PP3/2PB1N2/2QN1P1P/R1B1R1K1 w - - 2 15", "go nodes 300"});
  check(o.find("info depth 1 ") != std::string::npos && o.find("score ") != std::string::npos && o.find("bestmove") != std::string::npos,
        "go nodes 300 on a tactical position still reports a completed depth-1 score");
  o = run_uci({"position startpos", "go nodes 1"});
  check(o.find("info depth 1 ") != std::string::npos && o.find("bestmove") != std::string::npos, "go nodes 1 reports depth 1");
}

static void test_input_not_tied_to_output() {
  // PIPELINE-REVIEW.md item 11: a tied input stream flushes the output stream from the reader thread without the output mutex.
  std::ostringstream tied_to;
  std::istringstream in("quit\n");
  in.tie(&tied_to);
  std::ostringstream out;
  Uci u(out);
  u.loop(in);
  check(in.tie() == nullptr, "Uci::loop unties the input stream from the output (no unlocked flush racing the search thread)");
}

// ---- the accumulators inside the REAL search (qsearch, null moves + verification, aspiration re-searches, aborted searches) ----
static void test_search_accumulators() {
  static const char* FENS[] = {
      Position::START_FEN,
      "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
      "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
      "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
      "r3k2r/8/8/8/3pP3/8/8/R3K2R b KQkq e3 0 1",
      "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
      "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
      "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1"};
  std::uint64_t evals_checked = 0;
  long mism = 0;
  bool balanced = true;
  for (int mode = 0; mode < 2; ++mode) {
    auto net = std::make_shared<nnue::Network>(make_network(64, 31 + mode, mode));
    for (const char* f : FENS) {
      for (int variant = 0; variant < 3; ++variant) {  // full depth, aborted by a node limit, all S2 techniques on
        Position p; p.set_fen(f);
        Search s;
        s.ev_.set_network(net);
        Evaluator::set_verify(true);
        Limits lim;
        if (variant == 2) {
          // Continuation/history-reduction/correction/adaptive-LMR switches are
          // compile-time disabled in this frozen candidate. Keep the mutable
          // gravity option enabled while exercising its current search path.
          s.params.hist_gravity = 1;
          s.apply_params();
        }
        if (variant != 1) lim.depth = 7; else lim.nodes = 3000;
        s.run(p, {}, lim);
        mism += Evaluator::verify_mismatches();
        Evaluator::set_verify(false);
        balanced = balanced && s.ev_.depth() == 0;
        ++evals_checked;
      }
    }
  }
  check(mism == 0, "search with a network: incremental == refresh at every evaluation (" + std::to_string(evals_checked) + " searches, " + std::to_string(mism) + " mismatches)");
  check(balanced, "accumulator stack is balanced after complete and after node-limited searches");
}

static void test_hybrid_mode() {
  auto net = std::make_shared<nnue::Network>(make_network(64, 5, 0));
  Position p; p.set_fen("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1");
  Evaluator e;
  check(e.evaluate(p) == bt::evaluate(p), "no network: evaluation is the classical one");
  e.set_hybrid(true);
  check(e.evaluate(p) == bt::evaluate(p), "no network: hybrid mode has no effect");
  e.set_network(net); e.reset(p);
  e.set_hybrid(false);
  const int pure = e.evaluate(p);
  e.set_hybrid(true);
  check(e.evaluate(p) == pure + bt::evaluate(p), "hybrid evaluation = network + classical (side to move)");
  Position q; q.set_fen("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R b KQkq - 0 1");
  e.reset(q);
  check(e.evaluate(q) == nnue::evaluate(*net, e.top_acc(1), e.top_acc(0), nnue::output_bucket(q)) + bt::evaluate(q),
        "hybrid evaluation is relative to the side to move (black to move)");
  check(std::abs(pure) <= nnue::EVAL_LIMIT && nnue::EVAL_LIMIT + 5000 < VALUE_MATE_BOUND, "evaluation range cannot reach the mate bound");
}

static void test_search_defaults_unchanged() {
  // Pin the current N5 default search, including its enabled Futility and SEE pruning.
  std::ostringstream o;
  std::uint64_t nodes = bench(o, 5);
  check(nodes == 34018, "bench 5 node count matches the frozen N5 default search (" + std::to_string(nodes) + ")");
  std::string out = run_uci({"setoption name RFPMargin value 9999", "setoption name EvalMode value bogus", "position startpos", "go depth 3"});
  check(out.find("bestmove") != std::string::npos, "out-of-range tunable / bad EvalMode are tolerated");
}

int main(int argc, char** argv) {
  std::string dir = argc > 1 ? argv[1] : ".";
  test_sha();
  test_features();
  test_format();
  test_incremental();
  test_king_bucket_incremental();
  test_kernels();
  test_uci(dir);
  test_node_limit_robustness();
  test_input_not_tied_to_output();
  test_search_accumulators();
  test_hybrid_mode();
  test_search_defaults_unchanged();
  std::printf(fails ? "\n%d FAILED\n" : "\nall NNUE tests passed\n", fails);
  return fails ? 1 : 0;
}
