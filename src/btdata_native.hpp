#pragma once
#include <array>
#include <bit>
#include <cstdint>
#include <stdexcept>
#include <string>
#include "position.hpp"
#include "sha256.hpp"

namespace bt::data {
using Record = std::array<std::uint8_t, 32>;
inline Record pack(const Position& p, int score, std::uint32_t game) {
  if (score < -1000 || score > 1000) throw std::invalid_argument("score outside data range");
  Record r{};
  const U64 occ = p.occupied();
  if (std::popcount(occ) < 2 || std::popcount(occ) > 32) throw std::invalid_argument("piece count");
  for (int i = 0; i < 8; ++i) r[i] = std::uint8_t(occ >> (8*i));
  int k = 0;
  for (int sq = 0; sq < 64; ++sq) if ((occ >> sq) & 1) {
    const int piece = p.piece_on(sq);
    if (piece < 0 || piece > 11) throw std::invalid_argument("piece code");
    r[8+k/2] |= std::uint8_t(piece << (4*(k%2))); ++k;
  }
  const auto cp = std::uint16_t(std::int16_t(score));
  r[24] = std::uint8_t(cp); r[25] = std::uint8_t(cp >> 8);
  r[26] = 255; r[27] = std::uint8_t(p.side);
  for (int i = 0; i < 4; ++i) r[28+i] = std::uint8_t(game >> (8*i));
  return r;
}
inline void set_result(Record& r, int winner) {
  if (winner < -1 || winner > 1) throw std::invalid_argument("winner");
  r[26] = winner == -1 ? 1 : (winner == r[27] ? 2 : 0);
}
inline bool validation(std::uint64_t seed, std::uint32_t game, unsigned percent) {
  const auto key = std::to_string(seed) + ":split:" + std::to_string(game);
  const auto hash = Sha256::hash(key.data(), key.size());
  U64 h = 0;
  for (int i = 0; i < 8; ++i) h = (h << 8) | hash[i];
  return h % 100 < percent;
}
} // namespace bt::data
