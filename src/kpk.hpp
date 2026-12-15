#pragma once
#include "position.hpp"
#include <cstddef>
#include <vector>
namespace bt::kpk {
// A game-theoretic pawn-side win or draw, ignoring the 50-move counter.
// distance is a conservative plies-to-conversion bound, NOT distance to mate.
struct Result {
  bool valid = false;
  bool win = false;
  int distance = -1;
};
struct Pick {
  bool valid = false;
  Move move;
  int wdl = 0; // from side to move
  int distance = -1;
};
void initialize();
Result query(int strong_king, int pawn, int weak_king, bool pawn_side_to_move);
Result probe(const Position&);
bool applicable(const Position&);
Pick pick(const Position&, const std::vector<Move>& restricted = {});
struct Stats { std::size_t valid = 0, wins = 0; int max_distance = 0; };
Stats stats();
}
