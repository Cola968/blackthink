#include "nnue.hpp"
#include "attacks.hpp"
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

#if defined(_WIN32)
#ifndef NOMINMAX
#define NOMINMAX
#endif
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#endif
#include <cstdio>
#include <cstdlib>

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
template AlignedPtr<std::int8_t> aligned_array<std::int8_t>(std::size_t);
template AlignedPtr<float> aligned_array<float>(std::size_t);

// Large read-only weight tables: every engine process with the same net uses the same physical memory (less L3 pressure when several run).
// Each process writes identical bytes and compares them afterwards, so no start-up synchronisation is needed; on any problem a private copy is used.
#if defined(_WIN32)
void release_shared(void* p) { UnmapViewOfFile(p); }
#else
void release_shared(void*) {}
#endif
template <class T> static AlignedPtr<T> shared_copy(const T* src, std::size_t n, const std::array<std::uint8_t, 32>& id, const char* tag) {
#if defined(_WIN32)
  if (std::getenv("BT_SHARED_NET")) {
    const std::size_t bytes = n * sizeof(T);
    char name[128]; int k = std::snprintf(name, sizeof(name), "Local\\blackthink-%s-%zu-", tag, bytes);
    for (int i = 0; i < 16; ++i) k += std::snprintf(name + k, sizeof(name) - std::size_t(k), "%02x", unsigned(id[std::size_t(i)]));
    if (HANDLE h = CreateFileMappingA(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, DWORD(std::uint64_t(bytes) >> 32), DWORD(bytes), name)) {
      void* p = MapViewOfFile(h, FILE_MAP_ALL_ACCESS, 0, 0, bytes);
      CloseHandle(h);  // the view keeps the section alive
      if (p) {
        std::memcpy(p, src, bytes);
        DWORD old;
        if (std::memcmp(p, src, bytes) == 0 && VirtualProtect(p, bytes, PAGE_READONLY, &old)) return AlignedPtr<T>(static_cast<T*>(p), FreeDeleter{true});
        UnmapViewOfFile(p);
      }
    }
  }
#endif
  auto a = aligned_array<T>(n);
  std::memcpy(a.get(), src, n * sizeof(T));
  return a;
}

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

static std::shared_ptr<const Network> load_deep(const std::uint8_t* data, std::size_t size, std::string& error) {
  const bool a6 = size >= 68 && std::memcmp(data, "BTN6", 4) == 0, a5 = a6 || (size >= 52 && std::memcmp(data, "BTN5", 4) == 0);
  const std::size_t HEAD = a6 ? 68 : a5 ? 52 : 48;
  const std::size_t P1 = a6 ? rd<std::uint32_t>(data + 20) : 0, P2 = a6 ? rd<std::uint32_t>(data + 24) : 0, PW = a6 ? rd<std::uint32_t>(data + 28) : 0, PK = a6 ? rd<std::uint32_t>(data + 32) : 0;
  if (a6 && (P1 < 8 || P1 > 1024 || P1 % 8 || P2 < 8 || P2 > 1024 || P2 % 8 || PW < 32 || PW % 32 || PK > 1 || !(PW == rd<std::uint32_t>(data + 4) || 2 * PW <= rd<std::uint32_t>(data + 4)))) { error = "BTN6: unsupported pawn net"; return nullptr; }
  const std::uint32_t attacks = a5 ? rd<std::uint32_t>(data + 16) : 0;  // row count, bits 28-29: weight shift
  const int NTH = int(attacks & 0x0FFFFFFF), SHIFT = int(attacks >> 28);
  if (SHIFT != 0 && SHIFT != 2) { error = "BTN5: unsupported attack weight scale"; return nullptr; }
  auto fail = [&](const char* m) { error = std::string("BTN4: ") + m; return nullptr; };
  if (size < HEAD) return fail("short file");
  const int H = int(rd<std::uint32_t>(data + 4)), NF = NUM_FEATURES_KB;
  if (H < 64 || H > MAX_HIDDEN || H % 64 || rd<std::uint32_t>(data + 8) != A4_L1 || rd<std::uint32_t>(data + 12) != A4_L2) return fail("unsupported layer sizes");
  const std::size_t n1 = std::size_t(BUCKETS) * std::size_t(H) * A4_L1, floats = std::size_t(BUCKETS) * (A4_L1 + 2 * A4_L1 * A4_L2 + A4_L2 + A4_L2 + 1);
  if (a5 && !(a6 && NTH == 0) && NTH != THREAT_BLOCK && NTH != 2 * THREAT_BLOCK) return fail("unsupported number of attack inputs");
  if (size != HEAD + (std::size_t(NF) + 1) * std::size_t(H) * 2 + std::size_t(NTH) * std::size_t(H) + n1 + floats * 4 + (a6 ? (256 * P1 + P1 + P1 * P2 + P2 + P2 * PW) * 4 : 0)) return fail("wrong file size");
  const auto sum = Sha256::hash(data + HEAD, size - HEAD);
  if (std::memcmp(sum.data(), data + HEAD - 32, 32) != 0) return fail("checksum mismatch (corrupt file)");
  auto net = std::make_shared<Network>();
  net->num_threats = NTH;
  net->hidden = H; net->arch = 2; net->num_features = NF; net->bucket_scheme = BUCKETS_NON_PAWN_MATERIAL; net->mirrored = true;
  net->checksum = sum;
  const std::uint8_t* p = data + HEAD;
  auto take = [&]<class T>(AlignedPtr<T>& a, std::size_t n) { a = aligned_array<T>(n); std::memcpy(a.get(), p, n * sizeof(T)); p += n * sizeof(T); };
  net->l0w = shared_copy(reinterpret_cast<const std::int16_t*>(p), std::size_t(NF) * std::size_t(H), sum, "ft");
  p += std::size_t(NF) * std::size_t(H) * 2;
  take(net->l0b, std::size_t(H));
  if (NTH) {
    const std::int8_t* t = reinterpret_cast<const std::int8_t*>(p);
    int last = 0;  // last unit with any attack weight
    for (int f = 0; f < NTH; ++f) for (int i = H; i > last; --i) if (t[std::size_t(f) * std::size_t(H) + std::size_t(i - 1)]) { last = i; break; }
    const int TW = net->thr_width = std::max(64, (last + 63) / 64 * 64);
    std::vector<std::int8_t> rows(std::size_t(NTH) * std::size_t(TW));
    for (int f = 0; f < NTH; ++f) std::memcpy(&rows[std::size_t(f) * std::size_t(TW)], t + std::size_t(f) * std::size_t(H), std::size_t(TW));
    if (SHIFT) for (const std::int8_t v : rows) if (v > 15 || v < -15) return fail("attack weight out of range");
    net->thr_shift = SHIFT;
    std::array<bool, 144> used{};
    for (std::size_t f = 0; f < std::size_t(THREAT_BLOCK); ++f) for (std::size_t i = 0; i < std::size_t(TW) && !used[f / 64]; ++i) used[f / 64] = rows[f * std::size_t(TW) + i] != 0;
    for (int f = 0; f < 144; ++f) net->thr_live[std::size_t(f)] = NTH > THREAT_BLOCK || used[std::size_t(f)] || used[std::size_t((f / 12 + 6) % 12 * 12 + (f % 12 + 6) % 12)];
    net->thr = shared_copy(rows.data(), rows.size(), sum, "att");
    p += std::size_t(NTH) * std::size_t(H);
  }
  std::vector<int> max_abs(std::size_t(H), 0);
  for (std::size_t f = 0; f < std::size_t(NF); ++f)
    for (std::size_t i = 0; i < std::size_t(H); ++i) max_abs[i] = std::max(max_abs[i], std::abs(int(net->l0w[f * std::size_t(H) + i])));
  for (std::size_t i = 0; i < std::size_t(H); ++i)
    if (std::abs(int(net->l0b[i])) + ACC_BOUND_TERMS * max_abs[i] > 32767) return fail("accumulator overflow bound violated");
  net->deep = std::make_unique<Deep>();
  Deep& d = *net->deep;
  take(d.w1, n1);
  take(d.b1, std::size_t(BUCKETS) * A4_L1);
  take(d.w2, std::size_t(BUCKETS) * 2 * A4_L1 * A4_L2);
  take(d.b2, std::size_t(BUCKETS) * A4_L2);
  take(d.w3, std::size_t(BUCKETS) * A4_L2);
  take(d.b3, std::size_t(BUCKETS));
  if (a6) {
    net->pawn_net = std::make_unique<PawnNet>();
    PawnNet& q = *net->pawn_net;
    q.h1 = int(P1); q.h2 = int(P2); q.width = int(PW); q.kings = PK != 0;
    take(q.w1, 256 * P1); take(q.b1, P1); take(q.w2, P1 * P2); take(q.b2, P2); take(q.w3, P2 * PW);
  }
  return net;
}

std::shared_ptr<const Network> load_memory(const std::uint8_t* data, std::size_t size, std::string& error) {
  if (data && size >= 4 && (std::memcmp(data, "BTN4", 4) == 0 || std::memcmp(data, "BTN5", 4) == 0 || std::memcmp(data, "BTN6", 4) == 0)) return load_deep(data, size, error);
  auto fail = [&](const std::string& m) -> std::shared_ptr<const Network> {
    error = m;
    return nullptr;
  };
  if (!data || size < HEADER_BYTES) return fail("BTNN: file shorter than the 128-byte header");
  if (std::memcmp(data, "BTNN", 4) != 0) return fail("BTNN: wrong magic");
  const std::uint32_t version = rd<std::uint32_t>(data + 4);
  if (version != FILE_VERSION && version != FILE_VERSION_2) return fail("BTNN: unsupported version");
  const bool kb = version == FILE_VERSION_2;
  if (rd<std::uint32_t>(data + 8) != (kb ? ARCH_ID_2 : ARCH_ID)) return fail("BTNN: unsupported architecture id");
  const std::uint32_t fset = rd<std::uint32_t>(data + 12);
  if (kb ? (fset != FEATURE_SET_2 && fset != FEATURE_SET_3) : fset != FEATURE_SET) return fail("BTNN: unsupported feature set");
  const bool mir = kb && fset == FEATURE_SET_3;
  const int NF = kb ? NUM_FEATURES_KB : NUM_FEATURES;
  if (rd<std::uint32_t>(data + 16) != std::uint32_t(NF)) return fail("BTNN: wrong feature count");
  const std::uint32_t hidden = rd<std::uint32_t>(data + 20);
  if (hidden < MIN_HIDDEN || hidden > MAX_HIDDEN || hidden % HIDDEN_STEP != 0) return fail("BTNN: invalid hidden size");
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
  wr<std::uint32_t>(&out[4], kb ? FILE_VERSION_2 : FILE_VERSION);
  wr<std::uint32_t>(&out[8], kb ? ARCH_ID_2 : ARCH_ID);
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

// Indices of the nonzero 4-byte groups, eight at a time.
struct NnzTable {
  alignas(16) std::uint16_t idx[256][8]{};
  constexpr NnzTable() {
    for (int m = 0; m < 256; ++m) { int n = 0; for (int b = 0; b < 8; ++b) if (m >> b & 1) idx[m][n++] = std::uint16_t(b); }
  }
};
static constexpr NnzTable NNZ{};

__attribute__((target("avx2,fma,popcnt"))) static int evaluate_deep(const Network& net, const std::int16_t* stm, const std::int16_t* nstm, int bucket, const std::int16_t* extra0 = nullptr, const std::int16_t* extra1 = nullptr, const std::int16_t* pawn0 = nullptr, const std::int16_t* pawn1 = nullptr) {
  const int H = net.hidden, half = H / 2;
  const Deep& d = *net.deep;
  alignas(64) std::uint8_t x[MAX_HIDDEN];
  const __m256i zero = _mm256_setzero_si256(), qa = _mm256_set1_epi16(QA);
  for (int side = 0; side < 2; ++side) {  // clamp(a) * clamp(b) / 512 -> 0..127
    const std::int16_t* a = side ? nstm : stm;
    std::uint8_t* out = x + side * half;
    int first = 0;
    const std::int16_t *e = side ? extra1 : extra0, *g = side ? pawn1 : pawn0;
    if (e || g) {  // BT-A5: the first thr_width units see attacks; BT-P: the pawn output is added to the units they are multiplied with
      const __m128i shift = _mm_cvtsi32_si128(net.thr_shift);
      const int te = e ? net.thr_width : 0, tg = g ? net.pawn_net->width : 0;
      first = std::max(te, tg);
      for (int i = 0; i < first; i += 32) {
        auto prod = [&](int o) {
          __m256i s = _mm256_load_si256(reinterpret_cast<const __m256i*>(a + o)), t = _mm256_load_si256(reinterpret_cast<const __m256i*>(a + half + o));
          if (i < te) s = _mm256_add_epi16(s, _mm256_sll_epi16(_mm256_load_si256(reinterpret_cast<const __m256i*>(e + o)), shift));
          if (i < tg) t = _mm256_add_epi16(t, _mm256_load_si256(reinterpret_cast<const __m256i*>(g + o)));
          return _mm256_mulhi_epi16(_mm256_slli_epi16(_mm256_min_epi16(_mm256_max_epi16(s, zero), qa), 7), _mm256_min_epi16(t, qa));
        };
        const __m256i p = _mm256_packus_epi16(prod(i), prod(i + 16));
        _mm256_store_si256(reinterpret_cast<__m256i*>(out + i), _mm256_permute4x64_epi64(p, 0xD8));
      }
    }
    for (int i = first; i < half; i += 32) {
      auto prod = [&](int o) {
        const __m256i u = _mm256_min_epi16(_mm256_max_epi16(_mm256_load_si256(reinterpret_cast<const __m256i*>(a + o)), zero), qa);
        const __m256i v = _mm256_min_epi16(_mm256_load_si256(reinterpret_cast<const __m256i*>(a + half + o)), qa);  // negative values are cut by packus
        return _mm256_mulhi_epi16(_mm256_slli_epi16(u, 7), v);
      };
      const __m256i p = _mm256_packus_epi16(prod(i), prod(i + 16));
      _mm256_store_si256(reinterpret_cast<__m256i*>(out + i), _mm256_permute4x64_epi64(p, 0xD8));
    }
  }
  alignas(16) std::uint16_t nz[MAX_HIDDEN / 4 + 8];
  int n = 0;
  __m128i base = _mm_setzero_si128();
  const __m128i eight = _mm_set1_epi16(8);
  for (int i = 0; i < H; i += 32) {
    const __m256i v = _mm256_load_si256(reinterpret_cast<const __m256i*>(x + i));
    const unsigned m = unsigned(_mm256_movemask_ps(_mm256_castsi256_ps(_mm256_cmpgt_epi32(v, zero))));
    _mm_storeu_si128(reinterpret_cast<__m128i*>(nz + n), _mm_add_epi16(base, _mm_load_si128(reinterpret_cast<const __m128i*>(NNZ.idx[m]))));
    n += __builtin_popcount(m);
    base = _mm_add_epi16(base, eight);
  }
  const std::int8_t* w1 = d.w1.get() + std::size_t(bucket) * std::size_t(H) * A4_L1;
  const std::int32_t* groups = reinterpret_cast<const std::int32_t*>(x);
  const __m256i ones = _mm256_set1_epi16(1);
  __m256i s0 = zero, s1 = zero;
  int k = 0;
  for (; k + 1 < n; k += 2) {  // two groups share one widening: each product pair is at most 2 * 127 * 127, so madd first
    const __m256i g = _mm256_set1_epi32(groups[nz[k]]), h = _mm256_set1_epi32(groups[nz[k + 1]]);
    const __m256i* wg = reinterpret_cast<const __m256i*>(w1 + std::size_t(nz[k]) * 64);
    const __m256i* wh = reinterpret_cast<const __m256i*>(w1 + std::size_t(nz[k + 1]) * 64);
    s0 = _mm256_add_epi32(s0, _mm256_add_epi32(_mm256_madd_epi16(_mm256_maddubs_epi16(g, wg[0]), ones), _mm256_madd_epi16(_mm256_maddubs_epi16(h, wh[0]), ones)));
    s1 = _mm256_add_epi32(s1, _mm256_add_epi32(_mm256_madd_epi16(_mm256_maddubs_epi16(g, wg[1]), ones), _mm256_madd_epi16(_mm256_maddubs_epi16(h, wh[1]), ones)));
  }
  if (k < n) {
    const __m256i g = _mm256_set1_epi32(groups[nz[k]]);
    const __m256i* wg = reinterpret_cast<const __m256i*>(w1 + std::size_t(nz[k]) * 64);
    s0 = _mm256_add_epi32(s0, _mm256_madd_epi16(_mm256_maddubs_epi16(g, wg[0]), ones));
    s1 = _mm256_add_epi32(s1, _mm256_madd_epi16(_mm256_maddubs_epi16(g, wg[1]), ones));
  }
  const __m256 scale = _mm256_set1_ps(1.0f / (127.0f * 64.0f)), one = _mm256_set1_ps(1.0f), fz = _mm256_setzero_ps();
  const float* b1 = d.b1.get() + bucket * A4_L1;
  alignas(32) float act[2 * A4_L1];
  for (int i = 0; i < 2; ++i) {
    const __m256 v = _mm256_fmadd_ps(_mm256_cvtepi32_ps(i ? s1 : s0), scale, _mm256_load_ps(b1 + 8 * i));
    _mm256_store_ps(act + 8 * i, _mm256_min_ps(_mm256_max_ps(v, fz), one));
    _mm256_store_ps(act + 16 + 8 * i, _mm256_min_ps(_mm256_mul_ps(v, v), one));
  }
  const float *w2 = d.w2.get() + bucket * 2 * A4_L1 * A4_L2, *b2 = d.b2.get() + bucket * A4_L2, *w3 = d.w3.get() + bucket * A4_L2;
  __m256 h[4];
  for (int j = 0; j < 4; ++j) h[j] = _mm256_load_ps(b2 + 8 * j);
  for (int i = 0; i < 2 * A4_L1; ++i) {
    const __m256 v = _mm256_broadcast_ss(act + i);
    for (int j = 0; j < 4; ++j) h[j] = _mm256_fmadd_ps(v, _mm256_load_ps(w2 + i * A4_L2 + 8 * j), h[j]);
  }
  __m256 o = fz;
  for (int j = 0; j < 4; ++j) {
    const __m256 v = _mm256_min_ps(_mm256_max_ps(h[j], fz), one);
    o = _mm256_fmadd_ps(_mm256_mul_ps(v, v), _mm256_load_ps(w3 + 8 * j), o);
  }
  const __m128 q = _mm_add_ps(_mm256_castps256_ps128(o), _mm256_extractf128_ps(o, 1));
  const __m128 r = _mm_add_ps(q, _mm_movehl_ps(q, q));
  const float out = _mm_cvtss_f32(_mm_add_ss(r, _mm_shuffle_ps(r, r, 1))) + d.b3[std::size_t(bucket)];
  return std::clamp(int(out * float(SCALE)), -EVAL_LIMIT, EVAL_LIMIT);
}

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
  if (n.deep) return evaluate_deep(n, s, o, b);
  return simd_enabled() ? evaluate_avx2(n, s, o, b) : evaluate_scalar(n, s, o, b);
}
int evaluate_with_attacks(const Network& n, const std::int16_t* s, const std::int16_t* o, const std::int16_t* es, const std::int16_t* eo, int b, const std::int16_t* ps, const std::int16_t* po) { return evaluate_deep(n, s, o, b, es, eo, ps, po); }
void pawn_vector(const Network& net, const Position& pos, int persp, std::int16_t* out) {
  const PawnNet& q = *net.pawn_net;
  const int H = q.width, h1 = q.h1, h2 = q.h2;
  alignas(32) float a[1024], b[1024], y[MAX_HIDDEN];
  std::memcpy(a, q.b1.get(), std::size_t(h1) * 4);
  const int flip = (persp ? 56 : 0) ^ ((pos.king_sq(Color(persp)) & 7) >= 4 ? 7 : 0);
  for (int c = 0; c < 2; ++c)
    for (const PieceType t : {PAWN, KING}) {
      if (t == KING && !q.kings) break;
      for (U64 x = pos.pieces(Color(c), t); x; x &= x - 1) {
        const float* w = q.w1.get() + std::size_t((c != persp) * 128 + (t == KING) * 64 + (__builtin_ctzll(x) ^ flip)) * std::size_t(h1);
        for (int i = 0; i < h1; ++i) a[i] += w[i];
      }
    }
  std::memcpy(b, q.b2.get(), std::size_t(h2) * 4);
  for (int k = 0; k < h1; ++k) {
    const float v = std::min(a[k], 1.0f);
    if (v <= 0) continue;
    const float* w = q.w2.get() + std::size_t(k) * std::size_t(h2);
    for (int i = 0; i < h2; ++i) b[i] += v * w[i];
  }
  std::memset(y, 0, std::size_t(H) * 4);
  for (int k = 0; k < h2; ++k) {
    const float v = std::min(b[k], 1.0f);
    if (v <= 0) continue;
    const float* w = q.w3.get() + std::size_t(k) * std::size_t(H);
    for (int i = 0; i < H; ++i) y[i] += v * w[i];
  }
  for (int i = 0; i < H; i += 16) {
    auto cv = [&](int o) { return _mm256_cvtps_epi32(_mm256_mul_ps(_mm256_min_ps(_mm256_max_ps(_mm256_load_ps(y + i + o), _mm256_set1_ps(-2.0f)), _mm256_set1_ps(2.0f)), _mm256_set1_ps(255.0f))); };
    _mm256_storeu_si256(reinterpret_cast<__m256i*>(out + i), _mm256_permute4x64_epi64(_mm256_packs_epi32(cv(0), cv(8)), 0xD8));
  }
}
int threat_features(const Position& pos, bool two_kinds, int* white, int* black) {
  const U64 occ = pos.occupied();
  int flip[2];  // board turned for black, mirrored if the own king is on files e-h
  for (int p = 0; p < 2; ++p) flip[p] = (p ? 56 : 0) ^ ((pos.king_sq(Color(p)) & 7) >= 4 ? 7 : 0);
  int n = 0;
  for (U64 b = occ; b; b &= b - 1) {
    const int s = __builtin_ctzll(b), a = pos.piece_on(s), c = a / 6, t = a % 6;
    U64 x = 0;
    switch (t) {
      case PAWN: x = att::T.pawn[c][s]; break;
      case KNIGHT: x = att::T.knight[s]; break;
      case BISHOP: x = att::bishop(s, occ); break;
      case ROOK: x = att::rook(s, occ); break;
      case QUEEN: x = att::bishop(s, occ) | att::rook(s, occ); break;
      default: x = att::T.king[s];
    }
    for (x &= occ; x; x &= x - 1) {
      const int q = __builtin_ctzll(x), v = pos.piece_on(q), vc = v / 6, vt = v % 6;
      const int w = ((c * 6 + t) * 12 + v) * 64, k = (((c ^ 1) * 6 + t) * 12 + (vc ^ 1) * 6 + vt) * 64;
      if (n + 2 > MAX_THREATS) return n;
      white[n] = w + (q ^ flip[0]); black[n++] = k + (q ^ flip[1]);
      if (two_kinds) { white[n] = THREAT_BLOCK + w + (s ^ flip[0]); black[n++] = THREAT_BLOCK + k + (s ^ flip[1]); }
    }
  }
  return n;
}

__attribute__((target("avx2"))) void add_threat_rows(const Network& net, std::int16_t* acc, const int* rows, int n) {
  const int H = net.thr_width;
  for (int i = 0; i < H; i += 64) {  // four registers at a time, all rows
    __m256i r[4];
    for (int j = 0; j < 4; ++j) r[j] = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(acc + i + 16 * j));
    for (int k = 0; k < n; ++k) {
      const std::int8_t* w = net.thr.get() + std::size_t(rows[k]) * std::size_t(H) + i;
      for (int j = 0; j < 4; ++j) r[j] = _mm256_add_epi16(r[j], _mm256_cvtepi8_epi16(_mm_loadu_si128(reinterpret_cast<const __m128i*>(w + 16 * j))));
    }
    for (int j = 0; j < 4; ++j) _mm256_storeu_si256(reinterpret_cast<__m256i*>(acc + i + 16 * j), r[j]);
  }
}

static U64 ray_of(int p, int s, U64 occ) {
  switch (p % 6) {
    case PAWN: return att::T.pawn[p / 6][s];
    case KNIGHT: return att::T.knight[s];
    case BISHOP: return att::bishop(s, occ);
    case ROOK: return att::rook(s, occ);
    case QUEEN: return att::bishop(s, occ) | att::rook(s, occ);
    default: return att::T.king[s];
  }
}

__attribute__((target("avx2"))) void threat_state(const Position& pos, const ThreatState* from, ThreatState& st, U64& changed) {
  const U64 occ = st.occ = pos.occupied();
  for (int p = 0; p < 2; ++p) st.flip[p] = (p ? 56 : 0) ^ ((pos.king_sq(Color(p)) & 7) >= 4 ? 7 : 0);
  static_assert(sizeof(int) == 4);
  U64 same = 0;
  for (int i = 0; i < 64; i += 32) {  // the board as bytes, compared with the earlier one
    auto ld = [&](int o) { return _mm256_loadu_si256(reinterpret_cast<const __m256i*>(pos.board_data() + i + o)); };
    const __m256i b = _mm256_permutevar8x32_epi32(_mm256_packs_epi16(_mm256_packs_epi32(ld(0), ld(8)), _mm256_packs_epi32(ld(16), ld(24))), _mm256_setr_epi32(0, 4, 1, 5, 2, 6, 3, 7));
    _mm256_store_si256(reinterpret_cast<__m256i*>(st.piece + i), b);
    if (from) same |= U64(std::uint32_t(_mm256_movemask_epi8(_mm256_cmpeq_epi8(b, _mm256_load_si256(reinterpret_cast<const __m256i*>(from->piece + i)))))) << i;
  }
  changed = ~same;
  if (!from) {
    std::memset(st.ray, 0, sizeof(st.ray));
    for (U64 b = occ; b; b &= b - 1) { const int s = __builtin_ctzll(b); st.ray[s] = ray_of(st.piece[s], s, occ); }
    return;
  }
  std::memcpy(st.ray, from->ray, sizeof(st.ray));
  for (U64 b = changed; b; b &= b - 1) { const int s = __builtin_ctzll(b); st.ray[s] = occ >> s & 1 ? ray_of(st.piece[s], s, occ) : 0; }
  const U64 sliders = pos.pieces(WHITE, BISHOP) | pos.pieces(BLACK, BISHOP) | pos.pieces(WHITE, ROOK) | pos.pieces(BLACK, ROOK) | pos.pieces(WHITE, QUEEN) | pos.pieces(BLACK, QUEEN);
  for (U64 b = sliders & same; b; b &= b - 1) { const int s = __builtin_ctzll(b); if (st.ray[s] & changed) st.ray[s] = ray_of(st.piece[s], s, occ); }
}

__attribute__((target("avx2"))) bool threat_delta(const ThreatState* from, const ThreatState& to, U64 changed, const Network& net, ThreatDelta& d) {
  const bool two_kinds = net.num_threats > THREAT_BLOCK;
  int na = 0, ns = 0;
  static constexpr auto other = [](int p) { return p < 6 ? p + 6 : p - 6; };
  auto put = [&](int (*out)[MAX_THREATS], int& n, const ThreatState& st, int s, U64 x) {
    if (n + 2 * 8 > MAX_THREATS) return false;  // a piece attacks at most 8 occupied squares
    const int a = st.piece[s], b = other(a);
    const std::uint8_t* live = &net.thr_live[std::size_t(a) * 12];
    for (; x; x &= x - 1) {
      const int q = __builtin_ctzll(x), v = st.piece[q], w = (a * 12 + v) * 64, k = (b * 12 + other(v)) * 64;
      out[0][n] = w + (q ^ to.flip[0]); out[1][n] = k + (q ^ to.flip[1]); n += live[v];  // kinds without weights are overwritten by the next row
      if (two_kinds) { out[0][n] = THREAT_BLOCK + w + (s ^ to.flip[0]); out[1][n++] = THREAT_BLOCK + k + (s ^ to.flip[1]); }
    }
    return true;
  };
  d.n_add = d.n_sub = 0;
  if (!from) {
    for (U64 b = to.occ; b; b &= b - 1) { const int s = __builtin_ctzll(b); if (!put(d.add, na, to, s, to.ray[s] & to.occ)) return false; }
    d.n_add = na;
    return true;
  }
  U64 todo = 0;  // squares with a different attack set or with an attack on a changed square
  const __m256i oo = _mm256_set1_epi64x(static_cast<long long>(from->occ)), on = _mm256_set1_epi64x(static_cast<long long>(to.occ)), ch = _mm256_set1_epi64x(static_cast<long long>(changed));
  for (int i = 0; i < 64; i += 4) {
    const __m256i o = _mm256_and_si256(_mm256_load_si256(reinterpret_cast<const __m256i*>(from->ray + i)), oo), n = _mm256_and_si256(_mm256_load_si256(reinterpret_cast<const __m256i*>(to.ray + i)), on);
    const __m256i x = _mm256_or_si256(_mm256_xor_si256(o, n), _mm256_and_si256(_mm256_or_si256(o, n), ch));
    todo |= U64(15 ^ _mm256_movemask_pd(_mm256_castsi256_pd(_mm256_cmpeq_epi64(x, _mm256_setzero_si256())))) << i;
  }
  for (U64 b = todo | changed; b; b &= b - 1) {
    const int s = __builtin_ctzll(b);
    const U64 o = from->ray[s] & from->occ, n = to.ray[s] & to.occ;
    const bool same = !(changed >> s & 1);
    if (const U64 x = same ? o & (~n | changed) : o; x && !put(d.sub, ns, *from, s, x)) return false;
    if (const U64 x = same ? n & (~o | changed) : n; x && !put(d.add, na, to, s, x)) return false;
  }
  d.n_add = na; d.n_sub = ns;
  return true;
}

__attribute__((target("avx2"))) void apply_threat_rows(const Network& net, std::int16_t* dst, const std::int16_t* src, const int* add, int na, const int* sub, int ns) {
  const int H = net.thr_width;
  const std::int8_t *pa[MAX_THREATS], *ps[MAX_THREATS];
  for (int k = 0; k < na; ++k) pa[k] = net.thr.get() + std::size_t(add[k]) * std::size_t(H);
  for (int k = 0; k < ns; ++k) ps[k] = net.thr.get() + std::size_t(sub[k]) * std::size_t(H);
  if (net.thr_shift) {  // |weight| <= 15: eight rows are summed in int8 (at most 120) before the sum is widened
    for (int i = 0; i < H; i += 64) {
      __m256i v[4];
      for (int j = 0; j < 4; ++j) v[j] = src ? _mm256_load_si256(reinterpret_cast<const __m256i*>(src + i) + j) : _mm256_setzero_si256();
      int k = 0;  // rows used so far, first the added, then the removed ones
      while (k < na + ns) {
        __m256i x = _mm256_setzero_si256(), y = x;
        const int end = std::min(k + 8, na + ns), m = std::min(end, na);
        for (; k < m; ++k) {
          const __m256i* w = reinterpret_cast<const __m256i*>(pa[k] + i);
          x = _mm256_add_epi8(x, _mm256_loadu_si256(w)); y = _mm256_add_epi8(y, _mm256_loadu_si256(w + 1));
        }
        for (; k < end; ++k) {
          const __m256i* w = reinterpret_cast<const __m256i*>(ps[k - na] + i);
          x = _mm256_sub_epi8(x, _mm256_loadu_si256(w)); y = _mm256_sub_epi8(y, _mm256_loadu_si256(w + 1));
        }
        v[0] = _mm256_add_epi16(v[0], _mm256_cvtepi8_epi16(_mm256_castsi256_si128(x))); v[1] = _mm256_add_epi16(v[1], _mm256_cvtepi8_epi16(_mm256_extracti128_si256(x, 1)));
        v[2] = _mm256_add_epi16(v[2], _mm256_cvtepi8_epi16(_mm256_castsi256_si128(y))); v[3] = _mm256_add_epi16(v[3], _mm256_cvtepi8_epi16(_mm256_extracti128_si256(y, 1)));
      }
      for (int j = 0; j < 4; ++j) _mm256_store_si256(reinterpret_cast<__m256i*>(dst + i) + j, v[j]);
    }
    return;
  }
  auto row = [](const std::int8_t* w) { return _mm256_cvtepi8_epi16(_mm_loadu_si128(reinterpret_cast<const __m128i*>(w))); };
  for (int i = 0; i < H; i += 64) {
    __m256i a = _mm256_setzero_si256(), b = a, c = a, d = a;
    if (src) {
      const __m256i* v = reinterpret_cast<const __m256i*>(src + i);
      a = _mm256_loadu_si256(v); b = _mm256_loadu_si256(v + 1); c = _mm256_loadu_si256(v + 2); d = _mm256_loadu_si256(v + 3);
    }
    for (int k = 0; k < na; ++k) {
      const std::int8_t* w = pa[k] + i;
      a = _mm256_add_epi16(a, row(w)); b = _mm256_add_epi16(b, row(w + 16)); c = _mm256_add_epi16(c, row(w + 32)); d = _mm256_add_epi16(d, row(w + 48));
    }
    for (int k = 0; k < ns; ++k) {
      const std::int8_t* w = ps[k] + i;
      a = _mm256_sub_epi16(a, row(w)); b = _mm256_sub_epi16(b, row(w + 16)); c = _mm256_sub_epi16(c, row(w + 32)); d = _mm256_sub_epi16(d, row(w + 48));
    }
    __m256i* o = reinterpret_cast<__m256i*>(dst + i);
    _mm256_storeu_si256(o, a); _mm256_storeu_si256(o + 1, b); _mm256_storeu_si256(o + 2, c); _mm256_storeu_si256(o + 3, d);
  }
}
}  // namespace bt::nnue

