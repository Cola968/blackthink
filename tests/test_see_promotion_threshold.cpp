#include "see.hpp"
#include "movegen.hpp"
#include <iostream>
#include <utility>
using namespace bt;
int main() {
  // R captures Q (+950), opponent pawn captures R and promotes (+500+850).
  // With no further recapture, the original side loses exactly 400 cp.
  for (const auto& fixture : {std::pair{"7k/8/8/8/8/7K/p7/Rq6 w - - 0 1", "a1b1"},
                              std::pair{"rQ6/P7/7k/8/8/8/8/7K b - - 0 1", "a8b8"}}) {
    Position p;
    if (!p.set_fen(fixture.first)) return 2;
    const Move m = parse_uci_move(p, fixture.second);
    if (m == Move()) return 3;
    if (see_value(p, m) != -400) {
      std::cerr << fixture.second << ": expected -400, got " << see_value(p, m) << '\n';
      return 4;
    }
    for (int threshold = -1500; threshold <= 1000; ++threshold) {
      if (see_ge(p, m, threshold) != (threshold <= -400)) return 5;
    }
  }
  // White knight can capture the promoted queen: 950 - 500 - 850 + 950 = +550.
  Position p;
  if (!p.set_fen("7k/8/8/8/8/7K/p2N4/Rq6 w - - 0 1")) return 6;
  const Move m = parse_uci_move(p, "a1b1");
  if (m == Move() || see_value(p, m) != 550 || !see_ge(p, m, 550) || see_ge(p, m, 551)) return 7;
  std::cout << "promotion exchange threshold: PASS\n";
  return 0;
}
