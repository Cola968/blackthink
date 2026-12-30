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
constexpr int MIN_HIDDEN = 16, MAX_HIDDEN = 1536, HIDDEN_STEP = 16;
constexpr int BUCKETS = 8;
constexpr int QA = 255, QB = 64, SCALE = 400;
constexpr int EVAL_LIMIT = 20000;
constexpr int MAX_ACTIVE = 32;          // pieces on the board
constexpr int ACC_BOUND_TERMS = 40;     // see CONTRACT.md section 2
constexpr int L1_MAX_ABS = 128;
constexpr std::size_t HEADER_BYTES = 128;
constexpr std::uint32_t FILE_VERSION = 1, ARCH_ID = 1, FEATURE_SET = 1, ACTIVATION_SCRELU = 1;
constexpr std::uint32_t FILE_VERSION_2 = 2, ARCH_ID_2 = 2, FEATURE_SET_2 = 2;
constexpr std::uint32_t FEATURE_SET_3 = 3;  // BT-A3 (N7-A): like BT-A2 (same file size) but with horizontal king mirroring: king on files e-h => board mirrored, buckets = 4 rank pairs x 2 file pairs (a-b | c-d)  // BT-A2: king buckets; header flags = output-bucket scheme
enum BucketScheme : std::uint32_t { BUCKETS_PIECE_COUNT = 0, BUCKETS_NON_PAWN_MATERIAL = 1 };
constexpr std::size_t payload_bytes(int hidden, int features = NUM_FEATURES) { return (std::size_t(2) * features + 34) * hidden + 32; }
constexpr std::size_t MAX_FILE_BYTES = HEADER_BYTES + payload_bytes(MAX_HIDDEN, NUM_FEATURES_KB) + std::size_t(2) * 12 * 12 * 64 * MAX_HIDDEN + 65536;  // the largest BT-A5 file

void release_shared(void* p);
struct FreeDeleter {
  bool shared = false;  // a view of a named memory section (shared_copy)
  void operator()(void* p) const {
    if (shared) { release_shared(p); return; }
#if defined(_WIN32)
    _aligned_free(p);
#else
    std::free(p);
#endif
  }
};
template <class T> using AlignedPtr = std::unique_ptr<T[], FreeDeleter>;
template <class T> AlignedPtr<T> aligned_array(std::size_t n);  // 64-byte aligned, zero-initialised

// BT-A4 (Operation 3600): the A3 feature transformer, then pairwise products of the clamped accumulator halves (u8), an int8 layer H -> 16 per output
// bucket, and two small float layers (dual activation 32 -> 32 -> 1). File: "BTN4", u32 hidden, u32 l1, u32 l2, SHA-256 of the payload, payload.
constexpr int A4_L1 = 16, A4_L2 = 32;
struct Deep {
  AlignedPtr<std::int8_t> w1;  // [bucket][H / 4][16][4]
  AlignedPtr<float> b1, w2, b2, w3, b3;  // [bucket][16], [bucket][32 inputs][32], [bucket][32], [bucket][32], [bucket]
};

// BT-A5 (Operation 3700, own scheme): every attack on an occupied square is an input, added to the same accumulator (int8 rows).
// kind 0: attacker x attacked x square of the attacked piece; kind 1: the same with the attacker's square. File "BTN5": as BTN4 with u32 row count.
constexpr int THREAT_BLOCK = 12 * 12 * 64, MAX_THREATS = 256;

// BT-P (Operation 3700, own idea): a small net of its own for pawns and kings; its output is one value per accumulator unit, added to the piece rows.
// Pawns and kings change rarely, so the evaluator keeps the outputs in a table. File "BTN6": as BTN5 (row count may be 0) with u32 h1, u32 h2, u32 width, u32 kings (0: pawns only), floats at the end.
// width == hidden: added to all units; otherwise (at most half) to the first `width` units of the SECOND half, which multiply the units that see attacks.
struct PawnNet {
  int h1 = 0, h2 = 0, width = 0;
  bool kings = false;
  AlignedPtr<float> w1, b1, w2, b2, w3;  // [256][h1], [h1], [h1][h2], [h2], [h2][width]
};

struct Network {
  std::unique_ptr<PawnNet> pawn_net;  // set for BT-P
  AlignedPtr<std::int8_t> thr;   // [num_threats][thr_width], BT-A5 only
  int thr_width = 0;             // only the first thr_width accumulator units see attacks (rows are stored with this width)
  std::array<std::uint8_t, 144> thr_live{};  // attacker * 12 + attacked piece: 1 if a row of this kind has any weight for one of the two sides
  int thr_shift = 0;             // attack weights count 1 << thr_shift accumulator units each; with 2 every |weight| <= 15 (checked when loading)
  int num_threats = 0;           // 0, THREAT_BLOCK or 2 * THREAT_BLOCK
  std::unique_ptr<Deep> deep;    // set for BT-A4
  int hidden = 0;
  int arch = 1;                  // 1 = BT-A1 (768 features), 2 = BT-A2 (8 king buckets x 768)
  int num_features = NUM_FEATURES;
  std::uint32_t bucket_scheme = BUCKETS_PIECE_COUNT;
  bool mirrored = false;         // feature set 3 (N7-A): horizontal king mirroring
  bool king_buckets() const { return arch == 2; }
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
KingState king_state(int perspective, int ksq, bool mirrored = false);
int feature_index_kb(int perspective, int piece, int sq, KingState ks);
int output_bucket(const Position& pos, std::uint32_t scheme = BUCKETS_PIECE_COUNT);
// Active feature indices of `pos` for `perspective` (ascending piece order of the board scan); returns the count.
// Output of the pawn-king net for one perspective, in accumulator units.
void pawn_vector(const Network&, const Position& pos, int perspective, std::int16_t* out);
int active_features(const Position& pos, int perspective, int* out, bool king_buckets = false, bool mirrored = false);
// Adds (sign > 0) or subtracts the feature rows of `features` to/from `acc` (wrapping int16, order independent).
void add_rows(const Network&, std::int16_t* acc, const int* features, int n, bool subtract);

// Attack inputs of both perspectives (same order); returns the count per perspective.
int threat_features(const Position& pos, bool two_kinds, int* white, int* black);
void add_threat_rows(const Network&, std::int16_t* acc, const int* rows, int n);
// What the attack inputs of a position depend on; kept per ply so that the next evaluation only applies the difference.
struct ThreatState {
  alignas(32) U64 ray[64];      // attacked squares (occupied or not) per occupied square, 0 for empty squares
  alignas(32) std::uint8_t piece[64];
  U64 occ;
  int flip[2];
  bool ok = false;
};
struct ThreatDelta { int n_add = 0, n_sub = 0, add[2][MAX_THREATS], sub[2][MAX_THREATS]; };
// State of `pos`; with `from` (state of an earlier position) only the attacks touched by the changed squares are computed again.
// `changed` receives the squares whose content differs.
void threat_state(const Position& pos, const ThreatState* from, ThreatState& st, U64& changed);
// Rows to add and remove for both perspectives when going from `from` (nullptr = empty board) to `to`; false if a list would overflow.
bool threat_delta(const ThreatState* from, const ThreatState& to, U64 changed, const Network& net, ThreatDelta& d);
// evaluate() of a deep net with the attack accumulators (at most the first half of the units, scaled by thr_shift) added on the fly
int evaluate_with_attacks(const Network&, const std::int16_t* stm, const std::int16_t* nstm, const std::int16_t* stm_att, const std::int16_t* nstm_att, int bucket, const std::int16_t* stm_pawn = nullptr, const std::int16_t* nstm_pawn = nullptr);
void apply_threat_rows(const Network&, std::int16_t* dst, const std::int16_t* src, const int* add, int na, const int* sub, int ns);  // src nullptr = zero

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
