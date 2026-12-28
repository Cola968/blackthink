#pragma once
// Attack bitboards. Sliders use a table indexed by the parallel-bit-extract of the occupancy (BMI2) with a portable fallback.
#include <array>
#include <vector>
#include "types.hpp"
#ifdef __BMI2__
#include <immintrin.h>
#endif

namespace bt::att {
constexpr U64 bit(int s) { return U64(1) << s; }
constexpr U64 FILE_A = 0x0101010101010101ULL, FILE_H = FILE_A << 7, RANK_1 = 0xFFULL;

inline U64 pext(U64 v, U64 mask) {
#ifdef __BMI2__
  return _pext_u64(v, mask);
#else
  U64 r = 0;
  for (U64 b = 1; mask; b += b, mask &= mask - 1)
    if (v & mask & (0 - mask)) r |= b;
  return r;
#endif
}

struct Tables {
  U64 pawn[2][64]{}, knight[64]{}, king[64]{};
  U64 between[64][64]{}, line[64][64]{};  // between: squares strictly between two aligned squares; line: the whole line through both
  struct Slider { U64 mask = 0; std::uint32_t offset = 0; } rook[64], bishop[64];
  std::vector<U64> data;

  static U64 slow(int sq, U64 occ, bool diag) {
    static constexpr int D[8][2] = {{1, 1}, {1, -1}, {-1, 1}, {-1, -1}, {1, 0}, {-1, 0}, {0, 1}, {0, -1}};
    U64 a = 0;
    for (int d = diag ? 0 : 4, e = d + 4; d < e; ++d)
      for (int f = sq % 8 + D[d][0], r = sq / 8 + D[d][1]; f >= 0 && f < 8 && r >= 0 && r < 8; f += D[d][0], r += D[d][1]) {
        a |= bit(r * 8 + f);
        if (occ & bit(r * 8 + f)) break;
      }
    return a;
  }
  Tables() {
    for (int s = 0; s < 64; ++s)
      for (int t = 0; t < 64; ++t) {
        const int df = t % 8 - s % 8, dr = t / 8 - s / 8, af = df < 0 ? -df : df, ar = dr < 0 ? -dr : dr;
        if (af == 1 && dr == 1) pawn[WHITE][s] |= bit(t);
        if (af == 1 && dr == -1) pawn[BLACK][s] |= bit(t);
        if (af * ar == 2) knight[s] |= bit(t);
        if (af <= 1 && ar <= 1 && s != t) king[s] |= bit(t);
      }
    auto init = [&](Slider* sl, bool diag) {
      for (int s = 0; s < 64; ++s) {
        const U64 edges = ((RANK_1 | (RANK_1 << 56)) & ~(RANK_1 << (s & 56))) | ((FILE_A | FILE_H) & ~(FILE_A << (s & 7)));
        sl[s].mask = slow(s, 0, diag) & ~edges;
        sl[s].offset = std::uint32_t(data.size());
        const int n = __builtin_popcountll(sl[s].mask);
        data.resize(data.size() + (std::size_t(1) << n));
        U64 sub = 0;
        do { data[sl[s].offset + pext(sub, sl[s].mask)] = slow(s, sub, diag); sub = (sub - sl[s].mask) & sl[s].mask; } while (sub);
      }
    };
    init(bishop, true);
    init(rook, false);
    for (int s = 0; s < 64; ++s)
      for (int t = 0; t < 64; ++t)
        for (bool diag : {true, false})
          if (s != t && (slow(s, 0, diag) & bit(t))) {
            line[s][t] = (slow(s, 0, diag) & slow(t, 0, diag)) | bit(s) | bit(t);
            between[s][t] = slow(s, bit(t), diag) & slow(t, bit(s), diag);
          }
  }
};
extern const Tables T;

inline U64 rook(int s, U64 occ) { const auto& x = T.rook[s]; return T.data[x.offset + pext(occ, x.mask)]; }
inline U64 bishop(int s, U64 occ) { const auto& x = T.bishop[s]; return T.data[x.offset + pext(occ, x.mask)]; }
inline U64 pawn_all(Color c, U64 p) {
  return c == WHITE ? ((p & ~FILE_A) << 7) | ((p & ~FILE_H) << 9) : ((p & ~FILE_A) >> 9) | ((p & ~FILE_H) >> 7);
}
}  // namespace bt::att
