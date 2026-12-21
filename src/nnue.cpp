#include "nnue.hpp"
#include <algorithm>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <new>
#if defined(_WIN32)
#include <malloc.h>
#endif
#include "position.hpp"
#include "sha256.hpp"

#if defined(__GNUC__) && defined(__x86_64__)
#define BT_AVX2_KERNELS 1
#include <immintrin.h>
#define BT_TARGET_AVX2 __attribute__((target("avx2")))
#endif

namespace bt::nnue {

template <class T> AlignedPtr<T> aligned_array(std::size_t n) {
  std::size_t bytes = (n * sizeof(T) + 63) / 64 * 64;
  if (bytes == 0) bytes = 64;
#if defined(_WIN32)
  void* p = _aligned_malloc(bytes, 64);
#else
  void* p = std::aligned_alloc(64, bytes);
#endif
  if (!p) throw std::bad_alloc();
  std::memset(p, 0, bytes);
  return AlignedPtr<T>(static_cast<T*>(p));
}
template AlignedPtr<std::int16_t> aligned_array<std::int16_t>(std::size_t);
template AlignedPtr<std::int32_t> aligned_array<std::int32_t>(std::size_t);

// ------------------------------------------------------------------ features
int feature_index(int perspective, int piece, int sq) {
  const int rel = color_of(piece) == perspective ? 0 : 1;
  const int oriented = perspective == WHITE ? sq : (sq ^ 56);
  return rel * 384 + type_of(piece) * 64 + oriented;
}

KingState king_state(int perspective, int ksq, bool mirrored) {
  int o = perspective == WHITE ? ksq : (ksq ^ 56);  // own side at the bottom
  KingState ks;                                       // BT-A2: no mirroring (a BT-A1 net widens exactly, docs/V0.5/N4-ARCH.md)
  if (mirrored) {                                     // BT-A3 (N7-A): king on files e-h => mirror the whole board; file pair of the mirrored king
    ks.mirror = (o & 7) >= 4;
    const int f = ks.mirror ? 7 - (o & 7) : (o & 7);   // 0..3
    ks.bucket = ((o >> 3) >> 1) * 2 + (f >> 1);        // 4 rank pairs x 2 file pairs (a-b | c-d)
    return ks;
  }
  ks.mirror = false;
  ks.bucket = ((o >> 3) >> 1) * 2 + ((o & 7) >> 2);   // 4 rank pairs x 2 board halves (files a-d / e-h)
  return ks;
}

int feature_index_kb(int perspective, int piece, int sq, KingState ks) {
  const int rel = color_of(piece) == perspective ? 0 : 1;
  int oriented = perspective == WHITE ? sq : (sq ^ 56);
  if (ks.mirror) oriented ^= 7;
  return ks.bucket * NUM_FEATURES + rel * 384 + type_of(piece) * 64 + oriented;
}

int output_bucket(const Position& pos, std::uint32_t scheme) {
  if (scheme == BUCKETS_NON_PAWN_MATERIAL) {
    // knight/bishop 3, rook 5, queen 9, both sides (0..62) -> 8 buckets of width 8 (pawns do not count)
    const int npm = 3 * __builtin_popcountll(pos.pieces(WHITE, KNIGHT) | pos.pieces(WHITE, BISHOP)) +
                    3 * __builtin_popcountll(pos.pieces(BLACK, KNIGHT) | pos.pieces(BLACK, BISHOP)) +
                    5 * (__builtin_popcountll(pos.pieces(WHITE, ROOK)) + __builtin_popcountll(pos.pieces(BLACK, ROOK))) +
                    9 * (__builtin_popcountll(pos.pieces(WHITE, QUEEN)) + __builtin_popcountll(pos.pieces(BLACK, QUEEN)));
    return std::clamp(npm / 8, 0, BUCKETS - 1);
  }
  int n = __builtin_popcountll(pos.occupied());
  return std::clamp((n - 2) / 4, 0, BUCKETS - 1);
}

int active_features(const Position& pos, int perspective, int* out, bool king_buckets, bool mirrored) {
  int n = 0;
  const KingState ks = king_buckets ? king_state(perspective, pos.king_sq(Color(perspective)), mirrored) : KingState{};
  U64 occupied = pos.occupied();
  while (occupied) {
    const int sq = __builtin_ctzll(occupied);
    occupied &= occupied - 1;
    const int p = pos.piece_on(sq);
    out[n++] = king_buckets ? feature_index_kb(perspective, p, sq, ks) : feature_index(perspective, p, sq);
  }
  return n;
}

// ------------------------------------------------------------------ file format
namespace {
template <class T> T rd(const std::uint8_t* p) {
  T v;
  std::memcpy(&v, p, sizeof(T));
  return v;
}
template <class T> void wr(std::uint8_t* p, T v) { std::memcpy(p, &v, sizeof(T)); }

std::array<std::uint8_t, 32> file_checksum(const std::uint8_t* image, std::size_t size) {
  Sha256 s;
  s.update(image, 56);
  s.update(image + 88, 32);
  s.update(image + HEADER_BYTES, size - HEADER_BYTES);
  return s.finish();
}
}  // namespace

std::shared_ptr<const Network> load_memory(const std::uint8_t* data, std::size_t size, std::string& error) {
  auto fail = [&](const std::string& m) -> std::shared_ptr<const Network> {
    error = m;
    return nullptr;
  };
  if (!data || size < HEADER_BYTES) return fail("BTNN: file shorter than the 128-byte header");
  if (std::memcmp(data, "BTNN", 4) != 0) return fail("BTNN: wrong magic");
  const std::uint32_t version = rd<std::uint32_t>(data + 4);
  if (version != FILE_VERSION && version != FILE_VERSION_2 && version != FILE_VERSION_3) return fail("BTNN: unsupported version");
  const bool wide_a3 = version == FILE_VERSION_3;
  const bool kb = version == FILE_VERSION_2 || wide_a3;
  const std::uint32_t expected_arch = wide_a3 ? ARCH_ID_3 : (kb ? ARCH_ID_2 : ARCH_ID);
  if (rd<std::uint32_t>(data + 8) != expected_arch) return fail("BTNN: unsupported architecture id");
  const std::uint32_t fset = rd<std::uint32_t>(data + 12);
  if (wide_a3 ? fset != FEATURE_SET_3 :
      (kb ? (fset != FEATURE_SET_2 && fset != FEATURE_SET_3) : fset != FEATURE_SET))
    return fail("BTNN: unsupported feature set");
  const bool mir = kb && fset == FEATURE_SET_3;
  const int NF = kb ? NUM_FEATURES_KB : NUM_FEATURES;
  if (rd<std::uint32_t>(data + 16) != std::uint32_t(NF)) return fail("BTNN: wrong feature count");
  const std::uint32_t hidden = rd<std::uint32_t>(data + 20);
  const std::uint32_t max_hidden = wide_a3 ? MAX_HIDDEN_WIDE : MAX_HIDDEN;
  if (hidden < MIN_HIDDEN || hidden > max_hidden || hidden % HIDDEN_STEP != 0 ||
      (wide_a3 && hidden <= 512))
    return fail("BTNN: invalid hidden size for format version");
  if (rd<std::uint32_t>(data + 24) != BUCKETS) return fail("BTNN: wrong output bucket count");
  if (rd<std::uint32_t>(data + 28) != ACTIVATION_SCRELU) return fail("BTNN: unsupported activation");
  if (rd<std::int32_t>(data + 32) != QA || rd<std::int32_t>(data + 36) != QB || rd<std::int32_t>(data + 40) != SCALE)
    return fail("BTNN: quantisation constants differ from the engine's");
  const std::uint32_t flags = rd<std::uint32_t>(data + 44);  // v1: must be 0; v2: output-bucket scheme
  if (kb ? flags > BUCKETS_NON_PAWN_MATERIAL : flags != 0) return fail("BTNN: unknown flags");
  for (int i = 120; i < 128; ++i)
    if (data[i] != 0) return fail("BTNN: reserved header bytes are not zero");
  const std::size_t payload = payload_bytes(int(hidden), NF);
  if (rd<std::uint64_t>(data + 48) != payload) return fail("BTNN: payload size field does not match the hidden size");
  if (size != HEADER_BYTES + payload) return fail("BTNN: file size does not match the header");
  const auto sum = file_checksum(data, size);
  if (std::memcmp(sum.data(), data + 56, 32) != 0) return fail("BTNN: checksum mismatch (corrupt file)");

  auto net = std::make_shared<Network>();
  const int H = int(hidden);
  net->hidden = H;
  net->arch = kb ? 2 : 1;
  net->num_features = NF;
  net->bucket_scheme = kb ? flags : BUCKETS_PIECE_COUNT;
  net->mirrored = mir;
  net->l0w = aligned_array<std::int16_t>(std::size_t(NF) * H);
  net->l0b = aligned_array<std::int16_t>(H);
  net->l1w = aligned_array<std::int16_t>(std::size_t(BUCKETS) * 2 * H);
  net->l1b = aligned_array<std::int32_t>(BUCKETS);
  const std::uint8_t* p = data + HEADER_BYTES;
  std::memcpy(net->l0w.get(), p, std::size_t(NF) * H * 2); p += std::size_t(NF) * H * 2;
  std::memcpy(net->l0b.get(), p, std::size_t(H) * 2);      p += std::size_t(H) * 2;
  std::memcpy(net->l1w.get(), p, std::size_t(BUCKETS) * 2 * H * 2);   p += std::size_t(BUCKETS) * 2 * H * 2;
  std::memcpy(net->l1b.get(), p, std::size_t(BUCKETS) * 4);
  std::memcpy(net->provenance.data(), data + 88, 32);
  std::memcpy(net->checksum.data(), data + 56, 32);

  // Overflow bounds (CONTRACT.md section 2): these make int16 accumulators and int32 SIMD lanes safe by construction.
  std::vector<int> max_abs(H, 0);
  for (int f = 0; f < NF; ++f)
    for (int i = 0; i < H; ++i) max_abs[i] = std::max(max_abs[i], std::abs(int(net->l0w[std::size_t(f) * H + i])));
  for (int i = 0; i < H; ++i)
    if (std::abs(int(net->l0b[i])) + ACC_BOUND_TERMS * max_abs[i] > 32767)
      return fail("BTNN: accumulator overflow bound violated (hidden unit " + std::to_string(i) + ")");
  for (std::size_t i = 0; i < std::size_t(BUCKETS) * 2 * H; ++i)
    if (std::abs(int(net->l1w[i])) > L1_MAX_ABS) return fail("BTNN: output weight magnitude above 128");
  return net;
}

std::shared_ptr<const Network> load_file(const std::string& path, std::string& error) {
  std::ifstream f(path, std::ios::binary);
  if (!f) { error = "BTNN: cannot open " + path; return nullptr; }
  f.seekg(0, std::ios::end);
  const std::streamoff len = f.tellg();
  if (len < 0 || std::uint64_t(len) > MAX_FILE_BYTES) { error = "BTNN: file too large or unreadable"; return nullptr; }
  f.seekg(0, std::ios::beg);
  std::vector<std::uint8_t> buf(static_cast<std::size_t>(len));
  if (len > 0 && !f.read(reinterpret_cast<char*>(buf.data()), len)) { error = "BTNN: read error"; return nullptr; }
  return load_memory(buf.data(), buf.size(), error);
}

std::vector<std::uint8_t> serialise(const Network& net) {
  const int H = net.hidden, NF = net.num_features;
  const bool kb = net.king_buckets();
  std::vector<std::uint8_t> out(HEADER_BYTES + payload_bytes(H, NF), 0);
  std::memcpy(out.data(), "BTNN", 4);
  const bool wide_a3 = kb && net.mirrored && H > 512;
  wr<std::uint32_t>(&out[4], wide_a3 ? FILE_VERSION_3 : (kb ? FILE_VERSION_2 : FILE_VERSION));
  wr<std::uint32_t>(&out[8], wide_a3 ? ARCH_ID_3 : (kb ? ARCH_ID_2 : ARCH_ID));
  wr<std::uint32_t>(&out[12], kb ? (net.mirrored ? FEATURE_SET_3 : FEATURE_SET_2) : FEATURE_SET);
  wr<std::uint32_t>(&out[16], std::uint32_t(NF));
  if (kb) wr<std::uint32_t>(&out[44], net.bucket_scheme);
  wr<std::uint32_t>(&out[20], std::uint32_t(H));
  wr<std::uint32_t>(&out[24], BUCKETS);
  wr<std::uint32_t>(&out[28], ACTIVATION_SCRELU);
  wr<std::int32_t>(&out[32], QA);
  wr<std::int32_t>(&out[36], QB);
  wr<std::int32_t>(&out[40], SCALE);
  wr<std::uint64_t>(&out[48], payload_bytes(H, NF));
  std::memcpy(&out[88], net.provenance.data(), 32);
  std::uint8_t* p = out.data() + HEADER_BYTES;
  std::memcpy(p, net.l0w.get(), std::size_t(NF) * H * 2); p += std::size_t(NF) * H * 2;
  std::memcpy(p, net.l0b.get(), std::size_t(H) * 2);                p += std::size_t(H) * 2;
  std::memcpy(p, net.l1w.get(), std::size_t(BUCKETS) * 2 * H * 2);  p += std::size_t(BUCKETS) * 2 * H * 2;
  std::memcpy(p, net.l1b.get(), std::size_t(BUCKETS) * 4);
  const auto sum = file_checksum(out.data(), out.size());
  std::memcpy(&out[56], sum.data(), 32);
  return out;
}

// ------------------------------------------------------------------ scalar reference kernels
namespace {
inline std::int16_t wrap16(int v) { return static_cast<std::int16_t>(static_cast<std::uint16_t>(v)); }
}  // namespace

void refresh_scalar(const Network& net, std::int16_t* acc, const int* features, int n) {
  const int H = net.hidden;
  for (int i = 0; i < H; ++i) acc[i] = net.l0b[i];
  for (int k = 0; k < n; ++k) {
    const std::int16_t* w = net.l0w.get() + std::size_t(features[k]) * H;
    for (int i = 0; i < H; ++i) acc[i] = wrap16(int(acc[i]) + int(w[i]));
  }
}

void update_scalar(const Network& net, std::int16_t* child, const std::int16_t* parent, const FeatureDelta& d) {
  const int H = net.hidden;
  for (int i = 0; i < H; ++i) {
    int v = parent[i];
    for (int k = 0; k < d.n_sub; ++k) v -= net.l0w[std::size_t(d.sub[k]) * H + i];
    for (int k = 0; k < d.n_add; ++k) v += net.l0w[std::size_t(d.add[k]) * H + i];
    child[i] = wrap16(v);
  }
}

namespace {
std::int64_t finalize(const Network& net, std::int64_t S, int bucket) {
  const std::int64_t T = S + net.l1b[bucket];
  std::int64_t cp = T * SCALE / (std::int64_t(QA) * QA * QB);  // truncation toward zero (CONTRACT.md section 1)
  return std::clamp<std::int64_t>(cp, -EVAL_LIMIT, EVAL_LIMIT);
}
}  // namespace

int evaluate_scalar(const Network& net, const std::int16_t* stm_acc, const std::int16_t* nstm_acc, int bucket) {
  const int H = net.hidden;
  const std::int16_t* w = net.l1w.get() + std::size_t(bucket) * 2 * H;
  std::int64_t S = 0;
  for (int i = 0; i < H; ++i) {
    const int c = std::clamp<int>(stm_acc[i], 0, QA);
    S += std::int64_t(c * c) * w[i];
  }
  for (int i = 0; i < H; ++i) {
    const int c = std::clamp<int>(nstm_acc[i], 0, QA);
    S += std::int64_t(c * c) * w[H + i];
  }
  return int(finalize(net, S, bucket));
}

// ------------------------------------------------------------------ AVX2 kernels
#ifdef BT_AVX2_KERNELS
BT_TARGET_AVX2 void refresh_avx2(const Network& net, std::int16_t* acc, const int* features, int n) {
  const int H = net.hidden;
  for (int i = 0; i < H; i += 16)
    _mm256_storeu_si256(reinterpret_cast<__m256i*>(acc + i),
                        _mm256_loadu_si256(reinterpret_cast<const __m256i*>(net.l0b.get() + i)));
  for (int k = 0; k < n; ++k) {
    const std::int16_t* w = net.l0w.get() + std::size_t(features[k]) * H;
    for (int i = 0; i < H; i += 16) {
      __m256i a = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(acc + i));
      a = _mm256_add_epi16(a, _mm256_loadu_si256(reinterpret_cast<const __m256i*>(w + i)));
      _mm256_storeu_si256(reinterpret_cast<__m256i*>(acc + i), a);
    }
  }
}

// Specialize the common quiet/capture/castling deltas once, not for every
// 16-lane vector. All operations remain wrapping int16 as in the reference.
template<int NS, int NA>
BT_TARGET_AVX2 static void update_fixed(const Network& net, std::int16_t* child,
                                        const std::int16_t* parent, const FeatureDelta& d) {
  const int H = net.hidden;
  const std::int16_t* sub[2] = {}, *add[2] = {};
  for (int k = 0; k < NS; ++k) sub[k] = net.l0w.get() + std::size_t(d.sub[k]) * H;
  for (int k = 0; k < NA; ++k) add[k] = net.l0w.get() + std::size_t(d.add[k]) * H;
  for (int i = 0; i < H; i += 16) {
    __m256i v = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(parent + i));
    for (int k = 0; k < NS; ++k)
      v = _mm256_sub_epi16(v, _mm256_loadu_si256(reinterpret_cast<const __m256i*>(sub[k] + i)));
    for (int k = 0; k < NA; ++k)
      v = _mm256_add_epi16(v, _mm256_loadu_si256(reinterpret_cast<const __m256i*>(add[k] + i)));
    _mm256_storeu_si256(reinterpret_cast<__m256i*>(child + i), v);
  }
}
BT_TARGET_AVX2 void update_avx2(const Network& net, std::int16_t* child, const std::int16_t* parent, const FeatureDelta& d) {
  if (d.n_sub == 1 && d.n_add == 1) return update_fixed<1,1>(net,child,parent,d);
  if (d.n_sub == 2 && d.n_add == 1) return update_fixed<2,1>(net,child,parent,d);
  if (d.n_sub == 2 && d.n_add == 2) return update_fixed<2,2>(net,child,parent,d);
  // Scalar fallback for unusual feature delta combinations (kernel API).
  update_scalar(net,child,parent,d);
}

BT_TARGET_AVX2 static void add_rows_avx2(const Network& net, std::int16_t* acc, const int* features, int n, bool subtract) {
  const int H = net.hidden;
  for (int k = 0; k < n; ++k) {
    const std::int16_t* w = net.l0w.get() + std::size_t(features[k]) * H;
    for (int i = 0; i < H; i += 16) {
      __m256i a = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(acc + i));
      const __m256i r = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(w + i));
      a = subtract ? _mm256_sub_epi16(a, r) : _mm256_add_epi16(a, r);
      _mm256_storeu_si256(reinterpret_cast<__m256i*>(acc + i), a);
    }
  }
}

namespace {
BT_TARGET_AVX2 std::int64_t dense_half_avx2(const std::int16_t* acc, const std::int16_t* w, int H) {
  const __m256i zero = _mm256_setzero_si256(), qa = _mm256_set1_epi16(QA);
  __m256i sum = zero;
  for (int i = 0; i < H; i += 16) {
    __m256i v = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(acc + i));
    v = _mm256_min_epi16(_mm256_max_epi16(v, zero), qa);                          // clamp(0, QA)
    const __m256i t = _mm256_mullo_epi16(v, _mm256_loadu_si256(reinterpret_cast<const __m256i*>(w + i)));  // c*w, |.| <= 32640
    sum = _mm256_add_epi32(sum, _mm256_madd_epi16(t, v));                         // pair sums of c*c*w, int32 lanes
  }
  alignas(32) std::int32_t lanes[8];
  _mm256_store_si256(reinterpret_cast<__m256i*>(lanes), sum);
  std::int64_t s = 0;
  for (int k = 0; k < 8; ++k) s += lanes[k];  // reduced in 64 bits
  return s;
}
}  // namespace

BT_TARGET_AVX2 int evaluate_avx2(const Network& net, const std::int16_t* stm_acc, const std::int16_t* nstm_acc, int bucket) {
  const int H = net.hidden;
  const std::int16_t* w = net.l1w.get() + std::size_t(bucket) * 2 * H;
  const std::int64_t S = dense_half_avx2(stm_acc, w, H) + dense_half_avx2(nstm_acc, w + H, H);
  return int(finalize(net, S, bucket));
}

bool avx2_supported() {
  static const bool ok = __builtin_cpu_supports("avx2");
  return ok;
}
#else
static void add_rows_avx2(const Network&, std::int16_t*, const int*, int, bool) {}
void refresh_avx2(const Network& n, std::int16_t* a, const int* f, int c) { refresh_scalar(n, a, f, c); }
void update_avx2(const Network& n, std::int16_t* c, const std::int16_t* p, const FeatureDelta& d) { update_scalar(n, c, p, d); }
int evaluate_avx2(const Network& n, const std::int16_t* s, const std::int16_t* o, int b) { return evaluate_scalar(n, s, o, b); }
bool avx2_supported() { return false; }
#endif

// ------------------------------------------------------------------ dispatch
namespace {
bool g_simd = true;
}
void set_simd_enabled(bool on) { g_simd = on; }
bool simd_enabled() { return g_simd && avx2_supported(); }

void add_rows(const Network& net, std::int16_t* acc, const int* features, int n, bool subtract) {
  if (simd_enabled()) { add_rows_avx2(net, acc, features, n, subtract); return; }
  const int H = net.hidden;
  for (int k = 0; k < n; ++k) {
    const std::int16_t* w = net.l0w.get() + std::size_t(features[k]) * H;
    for (int i = 0; i < H; ++i) acc[i] = wrap16(int(acc[i]) + (subtract ? -int(w[i]) : int(w[i])));
  }
}

void refresh(const Network& n, std::int16_t* a, const int* f, int c) {
  if (simd_enabled()) refresh_avx2(n, a, f, c); else refresh_scalar(n, a, f, c);
}
void update(const Network& n, std::int16_t* c, const std::int16_t* p, const FeatureDelta& d) {
  if (simd_enabled()) update_avx2(n, c, p, d); else update_scalar(n, c, p, d);
}
int evaluate(const Network& n, const std::int16_t* s, const std::int16_t* o, int b) {
  return simd_enabled() ? evaluate_avx2(n, s, o, b) : evaluate_scalar(n, s, o, b);
}
}  // namespace bt::nnue

