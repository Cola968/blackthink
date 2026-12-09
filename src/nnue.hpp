#pragma once
// NNUE network, BTNN file loader and inference kernels. The specification is docs/V0.5/CONTRACT.md
// (arch BT-A1: (768 -> H)x2 -> 1, SCReLU, 8 output buckets). The scalar functions are the reference;
// the AVX2 functions must return identical integers (tests/test_nnue.cpp).
#include <array>
#include <bit>
#include <cstddef>
#include <cstdlib>
#if defined(_WIN32)
#include <malloc.h>
#endif
#include <vector>
#include <cstdint>
#include <memory>
#include <string>
#include "types.hpp"

namespace bt {
class Position;
namespace nnue {
static_assert(std::endian::native == std::endian::little, "BTNN files are little endian; big-endian hosts are not supported");

constexpr int NUM_FEATURES = 768;            // BT-A1 (arch 1)
constexpr int KING_BUCKETS = 8;              // BT-A2 (arch 2): 8 king buckets x 768 (4 rank pairs x 2 board halves, own side at the bottom)
constexpr int NUM_FEATURES_KB = NUM_FEATURES * KING_BUCKETS;
constexpr int PAWN_FEATURES = 276;           // BT-A3 (arch 3) = BT-A2 + pawn-structure features (docs/V0.5/N5-DESIGN.md)
constexpr int NUM_FEATURES_PF = NUM_FEATURES_KB + PAWN_FEATURES;
constexpr int MIN_HIDDEN = 16, MAX_HIDDEN = 512, HIDDEN_STEP = 16;
constexpr int BUCKETS = 8;
constexpr int QA = 255, QB = 64, SCALE = 400;
constexpr int EVAL_LIMIT = 20000;
constexpr int MAX_ACTIVE = 32;          // pieces on the board
constexpr int ACC_BOUND_TERMS = 40;     // see CONTRACT.md section 2
constexpr int ACC_BOUND_TERMS_A3 = 88;  // BT-A3: up to 32 piece features + 48 pawn-structure features, plus the same margin of 8
constexpr int L1_MAX_ABS = 128;
constexpr std::size_t HEADER_BYTES = 128;
constexpr std::uint32_t FILE_VERSION = 1, ARCH_ID = 1, FEATURE_SET = 1, ACTIVATION_SCRELU = 1;
constexpr std::uint32_t ACTIVATION_PAIRWISE = 2;  // BT-A2 files only: out = sum_i clamp(acc[i]) * clamp(acc[i + H/2]) * w[i] per side (L1 has H inputs instead of 2H)
constexpr std::uint32_t FILE_VERSION_2 = 2, ARCH_ID_2 = 2, FEATURE_SET_2 = 2;  // BT-A2: king buckets; header flags = output-bucket scheme
constexpr std::uint32_t ARCH_ID_3 = 3, FEATURE_SET_3 = 3;  // BT-A3: file version 2, arch 3, feature set 3
enum BucketScheme : std::uint32_t { BUCKETS_PIECE_COUNT = 0, BUCKETS_NON_PAWN_MATERIAL = 1 };
constexpr std::size_t payload_bytes(int hidden, int features = NUM_FEATURES, std::uint32_t activation = ACTIVATION_SCRELU) {
  return (std::size_t(2) * features + 2 + (activation == ACTIVATION_PAIRWISE ? 16 : 32)) * hidden + 32;
}
constexpr std::size_t MAX_FILE_BYTES = HEADER_BYTES + payload_bytes(MAX_HIDDEN, NUM_FEATURES_PF);

struct FreeDeleter {
  void operator()(void* p) const {
#if defined(_WIN32)
    _aligned_free(p);
#else
    std::free(p);
#endif
  }
};
template <class T> using AlignedPtr = std::unique_ptr<T[], FreeDeleter>;
template <class T> AlignedPtr<T> aligned_array(std::size_t n);  // 64-byte aligned, zero-initialised

struct Network {
  int hidden = 0;
  int arch = 1;                  // 1 = BT-A1 (768 features), 2 = BT-A2 (8 king buckets x 768), 3 = BT-A3 (A2 + 276 pawn-structure features)
  int num_features = NUM_FEATURES;
  std::uint32_t bucket_scheme = BUCKETS_PIECE_COUNT;
  std::uint32_t activation = ACTIVATION_SCRELU;   // SCReLU (A1/A2) or pairwise multiplication (A2 only)
  int l1_inputs() const { return activation == ACTIVATION_PAIRWISE ? hidden : 2 * hidden; }  // inputs of one output bucket
  bool king_buckets() const { return arch >= 2; }
  bool pawn_features() const { return arch == 3; }
  AlignedPtr<std::int16_t> l0w;  // [num_features][hidden], feature-major
  AlignedPtr<std::int16_t> l0b;  // [hidden]
  AlignedPtr<std::int16_t> l1w;  // [8][2*hidden], side-to-move half first
  AlignedPtr<std::int32_t> l1b;  // [8]
  std::array<std::uint8_t, 32> provenance{};  // SHA-256 of the training-data manifest (zero = unknown)
  std::array<std::uint8_t, 32> checksum{};    // checksum stored in (and verified against) the file
};

// Validates and loads a BTNN image. On any problem returns nullptr and sets `error` (one line); never throws for bad
// input, never reads outside [data, data+size).
std::shared_ptr<const Network> load_memory(const std::uint8_t* data, std::size_t size, std::string& error);
std::shared_ptr<const Network> load_file(const std::string& path, std::string& error);

// ---- features ----
int feature_index(int perspective, int piece, int sq);  // CONTRACT.md section 1
// BT-A2 (docs/V0.5/N4-ARCH.md): king bucket and file mirroring come from the perspective's own king square `ksq`.
struct KingState { int bucket = 0; bool mirror = false; int slot() const { return bucket * 2 + (mirror ? 1 : 0); } };
KingState king_state(int perspective, int ksq);
int feature_index_kb(int perspective, int piece, int sq, KingState ks);
int output_bucket(const Position& pos, std::uint32_t scheme = BUCKETS_PIECE_COUNT);
// Active feature indices of `pos` for `perspective` (ascending piece order of the board scan); returns the count.
int active_features(const Position& pos, int perspective, int* out, bool king_buckets = false, bool pawns = false);  // out must hold >= 96 entries with pawns
// BT-A3 pawn-structure features of one perspective as a 276-bit set (bit i = feature NUM_FEATURES_KB + i). Squares are oriented own-side-bottom.
// Groups (own = the perspective's pawns): defended pawn own 0..47, opp 48..95; phalanx (keyed by the left pawn) own 96..137, opp 138..179; passed pawn own 180..227, opp 228..275.
std::array<std::uint64_t, 5> pawn_feature_set(int perspective, std::uint64_t white_pawns, std::uint64_t black_pawns);
// Adds (sign > 0) or subtracts the feature rows of `features` to/from `acc` (wrapping int16, order independent).
void add_rows(const Network&, std::int16_t* acc, const int* features, int n, bool subtract);

struct FeatureDelta {
  int n_sub = 0, n_add = 0;
  int sub[2] = {0, 0}, add[2] = {0, 0};  // feature indices, one set per perspective
};

// ---- kernels (scalar = reference, avx2 = must be identical) ----
void refresh_scalar(const Network&, std::int16_t* acc, const int* features, int n);
void refresh_avx2(const Network&, std::int16_t* acc, const int* features, int n);
void update_scalar(const Network&, std::int16_t* child, const std::int16_t* parent, const FeatureDelta&);
void update_avx2(const Network&, std::int16_t* child, const std::int16_t* parent, const FeatureDelta&);
int evaluate_scalar(const Network&, const std::int16_t* stm_acc, const std::int16_t* nstm_acc, int bucket);
int evaluate_avx2(const Network&, const std::int16_t* stm_acc, const std::int16_t* nstm_acc, int bucket);

bool avx2_supported();            // CPU + build support
void set_simd_enabled(bool on);   // tests/benchmarks; default: enabled when supported
bool simd_enabled();
void refresh(const Network&, std::int16_t* acc, const int* features, int n);
void update(const Network&, std::int16_t* child, const std::int16_t* parent, const FeatureDelta&);
int evaluate(const Network&, const std::int16_t* stm_acc, const std::int16_t* nstm_acc, int bucket);

// Serialises a network (used by tests and by the C++ side of the format cross-check).
std::vector<std::uint8_t> serialise(const Network&);
}  // namespace nnue
}  // namespace bt
