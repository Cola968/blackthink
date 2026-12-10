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
void generate_legal(Position& pos, MoveList& out);
void generate_moves(Position& pos, MoveList& out, bool noisy_only);  // noisy_only: captures + promotions only, in generate_legal's relative order
void generate_pseudo(const Position& pos, MoveList& out);  // pseudo-legal moves, same order as generate_legal (legality not checked)
bool move_is_legal(Position& pos, Move m);                 // for a pseudo-legal move: leaves the own king safe
int count_legal_up_to(Position& pos, const MoveList& pseudo_moves, int limit);
bool has_legal_move(Position& pos);  // early exit at the first legal move (stalemate test for the noisy-only quiescence list)
std::uint64_t perft(Position& pos, int depth);
// Parses a UCI move string (e.g. e2e4, e7e8q) against the legal moves; returns Move() if illegal.
Move parse_uci_move(Position& pos, const std::string& s);
}  // namespace bt
