#pragma once
#include <vector>
#include "position.hpp"

namespace bt {
struct MoveList {
  Move m[256];
  int n = 0;
  void add(Move mv) { m[n++] = mv; }
  Move* begin() { return m; }
  Move* end() { return m + n; }
  const Move* begin() const { return m; }
  const Move* end() const { return m + n; }
};
void generate_legal(Position& pos, MoveList& out);
std::uint64_t perft(Position& pos, int depth);
}  // namespace bt
