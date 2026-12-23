// Parity harness: replays games with the engine's INCREMENTAL accumulator (push after push, like the search) and prints
// "<fen>;<eval>;<full-refresh match 0/1>" per position. Input lines: "<start fen>|<uci moves>". usage: parity_dump net.bnn < games.txt
#include <cstdio>
#include <iostream>
#include <memory>
#include <string>
#include <sstream>
#include <vector>
#include "../src/evaluator.hpp"
#include "../src/movegen.hpp"
#include "../src/nnue.hpp"
#include "../src/position.hpp"

int main(int argc, char** argv) {
  std::string err;
  auto net = argc > 1 ? bt::nnue::load_file(argv[1], err) : nullptr;
  if (!net) { std::fprintf(stderr, "cannot load net: %s\n", err.c_str()); return 2; }
  std::string line;
  long positions = 0, finny = 0, refreshes = 0;
  while (std::getline(std::cin, line)) {
    const auto bar = line.find('|');
    bt::Position pos;
    if (!pos.set_fen(line.substr(0, bar))) { std::fprintf(stderr, "bad fen: %s\n", line.c_str()); return 2; }
    bt::Evaluator ev;
    ev.set_network(net);
    ev.reset(pos);
    std::istringstream moves(line.substr(bar + 1));
    std::vector<bt::Undo> undo;
    undo.reserve(1024);  // the accumulator stack is sized for search depth: games are kept short by the generator
    std::string text;
    auto report = [&] {
      std::printf("%s;%d;%d\n", pos.fen().c_str(), ev.evaluate(pos), ev.top_matches_refresh(pos) ? 1 : 0);
      ++positions;
    };
    report();
    while (moves >> text) {
      bt::MoveList list;
      bt::generate_legal(pos, list);
      bool found = false;
      for (int i = 0; i < list.n; ++i) {
        const bt::Move m = list.m[i];
        if (m.str() != text) continue;
        ev.push(pos, m);
        undo.emplace_back();
        pos.make(m, undo.back());
        found = true;
        break;
      }
      if (!found) { std::fprintf(stderr, "illegal move %s\n", text.c_str()); return 2; }
      report();
    }
    finny += ev.finny_hits();
    refreshes += ev.refreshes();
  }
  std::fprintf(stderr, "positions %ld, king-bucket refreshes %ld, finny hits %ld\n", positions, refreshes, finny);
  return 0;
}
