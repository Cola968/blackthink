#include <cstdlib>
#include <iostream>
#include "uci.hpp"

int main(int argc, char** argv) {
  std::ios::sync_with_stdio(false);
  if (argc > 1 && std::string(argv[1]) == "bench") {
    bt::bench(std::cout, argc > 2 ? std::atoi(argv[2]) : 5);
    return 0;
  }
  bt::Uci uci(std::cout);
  uci.loop(std::cin);
  return 0;
}
