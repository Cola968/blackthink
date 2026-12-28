#pragma once
#include <string>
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
void generate_legal(Position& pos, MoveList& out, int known_check = -1);
void generate_legal_tactical(Position& pos, MoveList& out, int known_check = -1);  // captures and promotions only
void generate_legal_quiet(Position& pos, MoveList& out);
// Same moves for a side that is not in check and whose absolutely pinned pieces are already known.
void generate_tactical_nocheck(const Position& pos, MoveList& out, U64 pinned);
void generate_quiet_nocheck(const Position& pos, MoveList& out, U64 pinned);
bool is_legal(const Position& pos, Move m);  // side to move not in check
bool has_legal_move(Position& pos, int known_check = -1);
std::uint64_t perft(Position& pos, int depth);
// Parses a UCI move string (e.g. e2e4, e7e8q) against the legal moves; returns Move() if illegal.
Move parse_uci_move(Position& pos, const std::string& s);
}  // namespace bt

