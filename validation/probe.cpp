#include "movegen.hpp"
#include <chrono>
#include <iostream>

namespace {
bool same(const bt::Position& a, const bt::Position& b) {
  if (a.fen() != b.fen() || a.occupied() != b.occupied()) return false;
  for (auto color : {bt::WHITE, bt::BLACK}) {
    if (a.occupied(color) != b.occupied(color)) return false;
    for (int type = bt::PAWN; type <= bt::KING; ++type) {
      if (a.pieces(color, bt::PieceType(type)) != b.pieces(color, bt::PieceType(type))) return false;
    }
  }
  return true;
}

int benchmark(int trials) {
  using Clock = std::chrono::steady_clock;
  bt::Position p;
  const auto warmup = bt::perft(p, 5);
  if (warmup != 4865609) return 1;
  for (int trial = 0; trial < trials; ++trial) {
    const auto start = Clock::now();
    const auto nodes = bt::perft(p, 6);
    const auto seconds = std::chrono::duration<double>(Clock::now() - start).count();
    if (nodes != 119060324) return 1;
    std::cout << nodes << '\t' << seconds << '\t' << nodes / seconds << '\n';
  }
  return 0;
}
}

int main(int argc, char** argv) {
  if (argc == 2 && std::string(argv[1]) == "--bench") return benchmark(7);
  if (argc == 2 && std::string(argv[1]) == "--bench-once") return benchmark(1);
  for (std::string fen; std::getline(std::cin, fen);) {
    bt::Position position;
    if (!position.set_fen(fen)) {
      std::cout << "INVALID\n";
      continue;
    }
    const auto original = position;
    bt::MoveList moves;
    bt::generate_legal(position, moves);
    if (!same(position, original)) return 1;
    std::cout << "FEN\t" << position.fen() << '\n';
    for (auto move : moves) {
      bt::Undo undo;
      position.make(move, undo);
      std::cout << move.str() << '\t' << position.fen() << '\n';
      bt::Position parsed;
      if (!parsed.set_fen(position.fen()) || !same(position, parsed)) return 1;
      position.unmake(move, undo);
      if (!same(position, original)) return 1;
    }
    std::cout << "END\n";
  }
}
