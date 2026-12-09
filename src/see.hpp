#pragma once
#include "position.hpp"

namespace bt {
// Static exchange evaluation: does the capture sequence started by `m` on its target square,
// with both sides always recapturing with their least valuable attacker and free to stop,
// gain at least `threshold` centipawns for the side making `m`? Pins are ignored (standard SEE),
// kings only capture when the opponent has no attacker left. Castling counts as 0.
bool see_ge(const Position& pos, Move m, int threshold);
// Exact exchange value (binary search over see_ge); for tests and diagnostics.
int see_value(const Position& pos, Move m);
}  // namespace bt

