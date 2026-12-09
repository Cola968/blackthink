// usage: perft <depth> [fen...]   (prints per-move "divide" counts and the total)
#include <cstdio>
#include <charconv>
#include <string>
#include <string_view>
#include "movegen.hpp"
using namespace bt;
int main(int argc, char** argv) {
  if (argc < 2) { std::fprintf(stderr, "usage: perft <depth> [fen]\n"); return 1; }
  const std::string_view input = argv[1];
  int depth;
  const auto* end = input.data() + input.size();
  const auto parsed = std::from_chars(input.data(), end, depth);
  if (parsed.ec != std::errc{} || parsed.ptr != end || depth < 0) {
    std::fprintf(stderr, "depth must be a nonnegative integer\n");
    return 1;
  }
  std::string fen = Position::START_FEN;
  if (argc > 2) { fen.clear(); for (int i = 2; i < argc; ++i) fen += std::string(i > 2 ? " " : "") + argv[i]; }
  Position pos;
  if (!pos.set_fen(fen)) { std::fprintf(stderr, "invalid FEN\n"); return 1; }
  if (depth == 0) { std::printf("Nodes: 1\n"); return 0; }
  MoveList l; generate_legal(pos, l);
  unsigned long long total = 0;
  for (Move m : l) {
    Undo u; pos.make(m, u);
    unsigned long long c = depth > 1 ? perft(pos, depth - 1) : 1;
    pos.unmake(m, u);
    std::printf("%s: %llu\n", m.str().c_str(), c);
    total += c;
  }
  std::printf("\nNodes: %llu\n", total);
}

