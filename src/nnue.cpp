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
#elif defined(__GNUC__) && defined(__aarch64__)
#define BT_NEON_KERNELS 1  // ARM64: NEON (baseline on every aarch64 CPU) fills the "simd" slot; function names keep the *_avx2 suffix
#include <arm_neon.h>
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

KingState king_state(int perspective, int ksq) {
  int o = perspective == WHITE ? ksq : (ksq ^ 56);  // own side at the bottom
  KingState ks;                                       // no mirroring: a BT-A1 net widens exactly (docs/V0.5/N4-ARCH.md)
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

std::array<std::uint64_t, 5> pawn_feature_set(int perspective, std::uint64_t wp, std::uint64_t bp) {
  constexpr U64 FA = 0x0101010101010101ULL, FH = FA << 7, MID = 0x00FFFFFFFFFFFF00ULL;  // ranks 2..7 (indices 1..6)
  U64 own = perspective == WHITE ? wp : __builtin_bswap64(bp), opp = perspective == WHITE ? bp : __builtin_bswap64(wp);
  std::array<std::uint64_t, 5> set{};
  auto put = [&](int bit) { set[bit >> 6] |= 1ULL << (bit & 63); };
  const U64 own_att = ((own & ~FA) << 7) | ((own & ~FH) << 9);   // own pawns move north
  const U64 opp_att = ((opp & ~FA) >> 9) | ((opp & ~FH) >> 7);   // opponent pawns move south
  for (U64 b = own & own_att & MID; b; b &= b - 1) { int s = __builtin_ctzll(b); put(((s >> 3) - 1) * 8 + (s & 7)); }
  for (U64 b = opp & opp_att & MID; b; b &= b - 1) { int s = __builtin_ctzll(b); put(48 + ((s >> 3) - 1) * 8 + (s & 7)); }
  for (U64 b = own & (own >> 1) & ~FH & MID; b; b &= b - 1) { int s = __builtin_ctzll(b); put(96 + ((s >> 3) - 1) * 7 + (s & 7)); }
  for (U64 b = opp & (opp >> 1) & ~FH & MID; b; b &= b - 1) { int s = __builtin_ctzll(b); put(138 + ((s >> 3) - 1) * 7 + (s & 7)); }
  auto files = [&](int f) { return (FA << f) | (f > 0 ? FA << (f - 1) : 0) | (f < 7 ? FA << (f + 1) : 0); };
  for (U64 b = own & MID; b; b &= b - 1) {
    const int s = __builtin_ctzll(b), r = s >> 3, f = s & 7;
    if (!(opp & files(f) & (~0ULL << (8 * (r + 1))))) put(180 + (r - 1) * 8 + f);
  }
  for (U64 b = opp & MID; b; b &= b - 1) {
    const int s = __builtin_ctzll(b), r = s >> 3, f = s & 7;
    if (!(own & files(f) & ((1ULL << (8 * r)) - 1))) put(228 + (r - 1) * 8 + f);
  }
  return set;
}

int active_features(const Position& pos, int perspective, int* out, bool king_buckets, bool pawns) {
  int n = 0;
  const KingState ks = king_buckets ? king_state(perspective, pos.king_sq(Color(perspective))) : KingState{};
  for (int sq = 0; sq < 64; ++sq) {
    int p = pos.piece_on(sq);
    if (p != NO_PIECE) out[n++] = king_buckets ? feature_index_kb(perspective, p, sq, ks) : feature_index(perspective, p, sq);
  }
  if (pawns) {
    const auto set = pawn_feature_set(perspective, pos.pieces(WHITE, PAWN), pos.pieces(BLACK, PAWN));
    for (int w = 0; w < 5; ++w)
      for (U64 b = set[w]; b; b &= b - 1) out[n++] = NUM_FEATURES_KB + w * 64 + __builtin_ctzll(b);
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
  if (version != FILE_VERSION && version != FILE_VERSION_2) return fail("BTNN: unsupported version");
  const bool kb = version == FILE_VERSION_2;
  const std::uint32_t arch_id = rd<std::uint32_t>(data + 8);
  const bool a3 = kb && arch_id == ARCH_ID_3;
  if (arch_id != (kb ? (a3 ? ARCH_ID_3 : ARCH_ID_2) : ARCH_ID)) return fail("BTNN: unsupported architecture id");
  if (rd<std::uint32_t>(data + 12) != (a3 ? FEATURE_SET_3 : kb ? FEATURE_SET_2 : FEATURE_SET)) return fail("BTNN: unsupported feature set");
  const int NF = a3 ? NUM_FEATURES_PF : kb ? NUM_FEATURES_KB : NUM_FEATURES;
  if (rd<std::uint32_t>(data + 16) != std::uint32_t(NF)) return fail("BTNN: wrong feature count");
  const std::uint32_t hidden = rd<std::uint32_t>(data + 20);
  if (hidden < MIN_HIDDEN || hidden > MAX_HIDDEN || hidden % HIDDEN_STEP != 0) return fail("BTNN: invalid hidden size");
  if (rd<std::uint32_t>(data + 24) != BUCKETS) return fail("BTNN: wrong output bucket count");
  const std::uint32_t activation = rd<std::uint32_t>(data + 28);
  if (activation != ACTIVATION_SCRELU && !(kb && activation == ACTIVATION_PAIRWISE)) return fail("BTNN: unsupported activation");
  if (activation == ACTIVATION_PAIRWISE && hidden % 32 != 0) return fail("BTNN: pairwise activation needs a hidden size divisible by 32");
  if (rd<std::int32_t>(data + 32) != QA || rd<std::int32_t>(data + 36) != QB || rd<std::int32_t>(data + 40) != SCALE)
    return fail("BTNN: quantisation constants differ from the engine's");
  const std::uint32_t flags = rd<std::uint32_t>(data + 44);  // v1: must be 0; v2: output-bucket scheme
  if (kb ? flags > BUCKETS_NON_PAWN_MATERIAL : flags != 0) return fail("BTNN: unknown flags");
  for (int i = 120; i < 128; ++i)
    if (data[i] != 0) return fail("BTNN: reserved header bytes are not zero");
  const std::size_t payload = payload_bytes(int(hidden), NF, activation);
  if (rd<std::uint64_t>(data + 48) != payload) return fail("BTNN: payload size field does not match the hidden size");
  if (size != HEADER_BYTES + payload) return fail("BTNN: file size does not match the header");
  const auto sum = file_checksum(data, size);
  if (std::memcmp(sum.data(), data + 56, 32) != 0) return fail("BTNN: checksum mismatch (corrupt file)");

  auto net = std::make_shared<Network>();
  const int H = int(hidden);
  net->hidden = H;
  net->arch = a3 ? 3 : kb ? 2 : 1;
  net->num_features = NF;
  net->bucket_scheme = kb ? flags : BUCKETS_PIECE_COUNT;
  net->activation = activation;
  net->l0w = aligned_array<std::int16_t>(std::size_t(NF) * H);
  net->l0b = aligned_array<std::int16_t>(H);
  net->l1w = aligned_array<std::int16_t>(std::size_t(BUCKETS) * net->l1_inputs());
  net->l1b = aligned_array<std::int32_t>(BUCKETS);
  const std::uint8_t* p = data + HEADER_BYTES;
  std::memcpy(net->l0w.get(), p, std::size_t(NF) * H * 2); p += std::size_t(NF) * H * 2;
  std::memcpy(net->l0b.get(), p, std::size_t(H) * 2);      p += std::size_t(H) * 2;
  const std::size_t L1 = std::size_t(BUCKETS) * net->l1_inputs();
  std::memcpy(net->l1w.get(), p, L1 * 2);   p += L1 * 2;
  std::memcpy(net->l1b.get(), p, std::size_t(BUCKETS) * 4);
  std::memcpy(net->provenance.data(), data + 88, 32);
  std::memcpy(net->checksum.data(), data + 56, 32);

  // Overflow bounds (CONTRACT.md section 2): these make int16 accumulators and int32 SIMD lanes safe by construction.
  std::vector<int> max_abs(H, 0);
  for (int f = 0; f < NF; ++f)
    for (int i = 0; i < H; ++i) max_abs[i] = std::max(max_abs[i], std::abs(int(net->l0w[std::size_t(f) * H + i])));
  for (int i = 0; i < H; ++i)
    if (std::abs(int(net->l0b[i])) + (a3 ? ACC_BOUND_TERMS_A3 : ACC_BOUND_TERMS) * max_abs[i] > 32767)
      return fail("BTNN: accumulator overflow bound violated (hidden unit " + std::to_string(i) + ")");
  for (std::size_t i = 0; i < L1; ++i)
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
  std::vector<std::uint8_t> out(HEADER_BYTES + payload_bytes(H, NF, net.activation), 0);
  std::memcpy(out.data(), "BTNN", 4);
  wr<std::uint32_t>(&out[4], kb ? FILE_VERSION_2 : FILE_VERSION);
  wr<std::uint32_t>(&out[8], net.arch == 3 ? ARCH_ID_3 : kb ? ARCH_ID_2 : ARCH_ID);
  wr<std::uint32_t>(&out[12], net.arch == 3 ? FEATURE_SET_3 : kb ? FEATURE_SET_2 : FEATURE_SET);
  wr<std::uint32_t>(&out[16], std::uint32_t(NF));
  if (kb) wr<std::uint32_t>(&out[44], net.bucket_scheme);
  wr<std::uint32_t>(&out[20], std::uint32_t(H));
  wr<std::uint32_t>(&out[24], BUCKETS);
  wr<std::uint32_t>(&out[28], net.activation);
  wr<std::int32_t>(&out[32], QA);
  wr<std::int32_t>(&out[36], QB);
  wr<std::int32_t>(&out[40], SCALE);
  wr<std::uint64_t>(&out[48], payload_bytes(H, NF, net.activation));
  std::memcpy(&out[88], net.provenance.data(), 32);
  std::uint8_t* p = out.data() + HEADER_BYTES;
  std::memcpy(p, net.l0w.get(), std::size_t(NF) * H * 2); p += std::size_t(NF) * H * 2;
  std::memcpy(p, net.l0b.get(), std::size_t(H) * 2);                p += std::size_t(H) * 2;
  const std::size_t L1s = std::size_t(BUCKETS) * net.l1_inputs();
  std::memcpy(p, net.l1w.get(), L1s * 2);  p += L1s * 2;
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
  const std::int16_t* w = net.l1w.get() + std::size_t(bucket) * net.l1_inputs();
  std::int64_t S = 0;
  if (net.activation == ACTIVATION_PAIRWISE) {  // pairwise multiplication: first half of the accumulator times the second half
    const int h = H / 2;
    for (int i = 0; i < h; ++i)
      S += std::int64_t(std::clamp<int>(stm_acc[i], 0, QA) * std::clamp<int>(stm_acc[i + h], 0, QA)) * w[i];
    for (int i = 0; i < h; ++i)
      S += std::int64_t(std::clamp<int>(nstm_acc[i], 0, QA) * std::clamp<int>(nstm_acc[i + h], 0, QA)) * w[h + i];
    return int(finalize(net, S, bucket));
  }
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

// Specialise the three actual chess-move shapes. Dispatch once per
// accumulator, not once per 16-lane block. Keep generic fallback below.
template<int NS, int NA>
BT_TARGET_AVX2 static void update_shape(const Network& net, std::int16_t* child,
    const std::int16_t* parent, const FeatureDelta& d) {
  const int H = net.hidden;
  const auto* sub0 = net.l0w.get() + std::size_t(d.sub[0]) * H;
  const auto* sub1 = net.l0w.get() + std::size_t(d.sub[1]) * H;
  const auto* add0 = net.l0w.get() + std::size_t(d.add[0]) * H;
  const auto* add1 = net.l0w.get() + std::size_t(d.add[1]) * H;
  for (int i = 0; i < H; i += 16) {
    auto v = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(parent + i));
    v = _mm256_sub_epi16(v, _mm256_loadu_si256(reinterpret_cast<const __m256i*>(sub0 + i)));
    if constexpr (NS == 2)
      v = _mm256_sub_epi16(v, _mm256_loadu_si256(reinterpret_cast<const __m256i*>(sub1 + i)));
    v = _mm256_add_epi16(v, _mm256_loadu_si256(reinterpret_cast<const __m256i*>(add0 + i)));
    if constexpr (NA == 2)
      v = _mm256_add_epi16(v, _mm256_loadu_si256(reinterpret_cast<const __m256i*>(add1 + i)));
    _mm256_storeu_si256(reinterpret_cast<__m256i*>(child + i), v);
  }
}

BT_TARGET_AVX2 void update_avx2(const Network& net, std::int16_t* child, const std::int16_t* parent, const FeatureDelta& d) {
  if (d.n_sub == 1 && d.n_add == 1) return update_shape<1,1>(net, child, parent, d);
  if (d.n_sub == 2 && d.n_add == 1) return update_shape<2,1>(net, child, parent, d);
  if (d.n_sub == 2 && d.n_add == 2) return update_shape<2,2>(net, child, parent, d);
  const int H = net.hidden;
  const std::int16_t* sub[2] = {net.l0w.get() + std::size_t(d.sub[0]) * H, net.l0w.get() + std::size_t(d.sub[1]) * H};
  const std::int16_t* add[2] = {net.l0w.get() + std::size_t(d.add[0]) * H, net.l0w.get() + std::size_t(d.add[1]) * H};
  for (int i = 0; i < H; i += 16) {
    __m256i v = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(parent + i));
    for (int k = 0; k < d.n_sub; ++k)
      v = _mm256_sub_epi16(v, _mm256_loadu_si256(reinterpret_cast<const __m256i*>(sub[k] + i)));
    for (int k = 0; k < d.n_add; ++k)
      v = _mm256_add_epi16(v, _mm256_loadu_si256(reinterpret_cast<const __m256i*>(add[k] + i)));
    _mm256_storeu_si256(reinterpret_cast<__m256i*>(child + i), v);
  }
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

namespace {
// pairwise half: sum_i clamp(a[i]) * clamp(a[i + h]) * w[i], h = H/2 (a multiple of 16). c1*w fits int16 (<= 255*128), madd with c2 gives int32 pair sums.
BT_TARGET_AVX2 std::int64_t pairwise_half_avx2(const std::int16_t* acc, const std::int16_t* w, int h) {
  const __m256i zero = _mm256_setzero_si256(), qa = _mm256_set1_epi16(QA);
  __m256i sum = zero;
  for (int i = 0; i < h; i += 16) {
    __m256i c1 = _mm256_min_epi16(_mm256_max_epi16(_mm256_loadu_si256(reinterpret_cast<const __m256i*>(acc + i)), zero), qa);
    __m256i c2 = _mm256_min_epi16(_mm256_max_epi16(_mm256_loadu_si256(reinterpret_cast<const __m256i*>(acc + h + i)), zero), qa);
    const __m256i t = _mm256_mullo_epi16(c1, _mm256_loadu_si256(reinterpret_cast<const __m256i*>(w + i)));
    sum = _mm256_add_epi32(sum, _mm256_madd_epi16(t, c2));
  }
  alignas(32) std::int32_t lanes[8];
  _mm256_store_si256(reinterpret_cast<__m256i*>(lanes), sum);
  std::int64_t s = 0;
  for (int k = 0; k < 8; ++k) s += lanes[k];
  return s;
}
}  // namespace

BT_TARGET_AVX2 int evaluate_avx2(const Network& net, const std::int16_t* stm_acc, const std::int16_t* nstm_acc, int bucket) {
  const int H = net.hidden;
  const std::int16_t* w = net.l1w.get() + std::size_t(bucket) * net.l1_inputs();
  if (net.activation == ACTIVATION_PAIRWISE) {
    const int h = H / 2;
    return int(finalize(net, pairwise_half_avx2(stm_acc, w, h) + pairwise_half_avx2(nstm_acc, w + h, h), bucket));
  }
  const std::int64_t S = dense_half_avx2(stm_acc, w, H) + dense_half_avx2(nstm_acc, w + H, H);
  return int(finalize(net, S, bucket));
}

bool avx2_supported() {
  static const bool ok = __builtin_cpu_supports("avx2");
  return ok;
}
#elif defined(BT_NEON_KERNELS)
// ------------------------------------------------------------------ NEON kernels (aarch64). Integer arithmetic, bit-identical to the scalar reference.
void refresh_avx2(const Network& net, std::int16_t* acc, const int* features, int n) {
  const int H = net.hidden;
  for (int i = 0; i < H; i += 8) vst1q_s16(acc + i, vld1q_s16(net.l0b.get() + i));
  for (int k = 0; k < n; ++k) {
    const std::int16_t* w = net.l0w.get() + std::size_t(features[k]) * H;
    for (int i = 0; i < H; i += 8) vst1q_s16(acc + i, vaddq_s16(vld1q_s16(acc + i), vld1q_s16(w + i)));
  }
}
void update_avx2(const Network& net, std::int16_t* child, const std::int16_t* parent, const FeatureDelta& d) {
  const int H = net.hidden;
  const std::int16_t* sub[2] = {net.l0w.get() + std::size_t(d.sub[0]) * H, net.l0w.get() + std::size_t(d.sub[1]) * H};
  const std::int16_t* add[2] = {net.l0w.get() + std::size_t(d.add[0]) * H, net.l0w.get() + std::size_t(d.add[1]) * H};
  for (int i = 0; i < H; i += 8) {
    int16x8_t v = vld1q_s16(parent + i);
    for (int k = 0; k < d.n_sub; ++k) v = vsubq_s16(v, vld1q_s16(sub[k] + i));
    for (int k = 0; k < d.n_add; ++k) v = vaddq_s16(v, vld1q_s16(add[k] + i));
    vst1q_s16(child + i, v);
  }
}
static void add_rows_avx2(const Network& net, std::int16_t* acc, const int* features, int n, bool subtract) {
  const int H = net.hidden;
  for (int k = 0; k < n; ++k) {
    const std::int16_t* w = net.l0w.get() + std::size_t(features[k]) * H;
    for (int i = 0; i < H; i += 8) {
      const int16x8_t a = vld1q_s16(acc + i), r = vld1q_s16(w + i);
      vst1q_s16(acc + i, subtract ? vsubq_s16(a, r) : vaddq_s16(a, r));
    }
  }
}
namespace {
inline int16x8_t clamp_qa(int16x8_t v) { return vminq_s16(vmaxq_s16(v, vdupq_n_s16(0)), vdupq_n_s16(QA)); }
inline std::int64_t hsum(int32x4_t s) { return std::int64_t(vgetq_lane_s32(s, 0)) + vgetq_lane_s32(s, 1) + vgetq_lane_s32(s, 2) + vgetq_lane_s32(s, 3); }
std::int64_t dense_half_neon(const std::int16_t* acc, const std::int16_t* w, int H) {
  int32x4_t sum = vdupq_n_s32(0);
  for (int i = 0; i < H; i += 8) {
    const int16x8_t v = clamp_qa(vld1q_s16(acc + i));
    const int16x8_t t = vmulq_s16(v, vld1q_s16(w + i));  // c*w fits int16 (|.| <= 32640), as in the AVX2 path
    sum = vmlal_s16(sum, vget_low_s16(t), vget_low_s16(v));
    sum = vmlal_high_s16(sum, t, v);
  }
  return hsum(sum);
}
std::int64_t pairwise_half_neon(const std::int16_t* acc, const std::int16_t* w, int h) {
  int32x4_t sum = vdupq_n_s32(0);
  for (int i = 0; i < h; i += 8) {
    const int16x8_t c1 = clamp_qa(vld1q_s16(acc + i)), c2 = clamp_qa(vld1q_s16(acc + h + i));
    const int16x8_t t = vmulq_s16(c1, vld1q_s16(w + i));
    sum = vmlal_s16(sum, vget_low_s16(t), vget_low_s16(c2));
    sum = vmlal_high_s16(sum, t, c2);
  }
  return hsum(sum);
}
}  // namespace
int evaluate_avx2(const Network& net, const std::int16_t* stm_acc, const std::int16_t* nstm_acc, int bucket) {
  const int H = net.hidden;
  const std::int16_t* w = net.l1w.get() + std::size_t(bucket) * net.l1_inputs();
  if (net.activation == ACTIVATION_PAIRWISE) {
    const int h = H / 2;
    return int(finalize(net, pairwise_half_neon(stm_acc, w, h) + pairwise_half_neon(nstm_acc, w + h, h), bucket));
  }
  return int(finalize(net, dense_half_neon(stm_acc, w, H) + dense_half_neon(nstm_acc, w + H, H), bucket));
}
bool avx2_supported() { return true; }  // NEON is mandatory on aarch64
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
