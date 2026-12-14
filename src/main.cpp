#include <cstdlib>
#include <iostream>
#include "evaluator.hpp"
#include "uci.hpp"

int main(int argc, char** argv) {
  std::ios::sync_with_stdio(false);
  if (argc > 1 && std::string(argv[1]) == "bench") {
    std::shared_ptr<const bt::nnue::Network> net;
    if (argc > 3) {  // bench <depth> <network file>: same positions with the NNUE evaluation
      std::string err;
      net = bt::nnue::load_file(argv[3], err);
      if (!net) { std::cerr << err << '\n'; return 1; }
    }
    for (int i = 4; i < argc; ++i) {
      if (std::string(argv[i]) == "scalar") bt::nnue::set_simd_enabled(false);  // reference kernels
      if (std::string(argv[i]) == "lazy") bt::Evaluator::set_lazy(true);         // N6 perf: lazy accumulators (bit-identical)
    }
    bt::bench(std::cout, argc > 2 ? std::atoi(argv[2]) : 5, net);
    return 0;
  }
  bt::Uci uci(std::cout);
  uci.loop(std::cin);
  return 0;
}
