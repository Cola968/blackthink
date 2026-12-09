#pragma once
#include "position.hpp"

namespace bt {
// Static evaluation in centipawns from the side to move's point of view.
int evaluate(const Position& pos);
// Material value used by move ordering (MVV-LVA) and reporting.
constexpr int PIECE_VALUE[6] = {100, 310, 330, 500, 950, 0};
}  // namespace bt

