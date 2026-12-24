// Writes a deterministic random (untrained!) BTNN file: gen_testnet <out> <hidden> <seed> [mode]
#include <cstdio>
#include <cstdlib>
#include "nnue_testutil.hpp"
int main(int argc, char** argv) {
  if (argc < 4) { std::fprintf(stderr, "usage: gen_testnet <out> <hidden> <seed> [mode 0|1]\n"); return 2; }
  auto net = bt::testutil::make_network(std::atoi(argv[2]), std::strtoull(argv[3], nullptr, 10), argc > 4 ? std::atoi(argv[4]) : 0);
  auto img = bt::nnue::serialise(net);
  std::FILE* f = std::fopen(argv[1], "wb");
  if (!f || std::fwrite(img.data(), 1, img.size(), f) != img.size()) return 1;
  std::fclose(f);
  return 0;
}
