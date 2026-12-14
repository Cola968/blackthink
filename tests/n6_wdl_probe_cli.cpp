#include "syzygy_wdl.hpp"
#include <iostream>
#include <string>
int main(int argc, char** argv) {
  if (argc != 2 || !bt::syzygy::configure(argv[1])) return 2;
  for (std::string fen; std::getline(std::cin,fen);) {
    bt::Position p;
    if (!p.set_fen(fen)) { std::cout << "invalid\n"; continue; }
    switch(bt::syzygy::probe(p)) {
      case bt::syzygy::Wdl::Win: std::cout << "1\n"; break;
      case bt::syzygy::Wdl::Loss: std::cout << "-1\n"; break;
      case bt::syzygy::Wdl::Draw: std::cout << "0\n"; break;
      default: std::cout << "unknown\n"; break;
    }
  }
}
