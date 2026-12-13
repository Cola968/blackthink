#include <cstdlib>
#include <charconv>
#include <memory>
#include <string_view>
#include "movegen.hpp"
#include <iostream>
#include "uci.hpp"

namespace {
// Direct fixed-node labeling: same Search::run and network as UCI;
// explicit history/TT policy and full FEN per row. Output is diagnostic TSV,
// not an approved pack: the block supervisor must check every returned ID.
int label_batch(int argc, char** argv) {
  if (argc != 6) {
    std::cerr << "usage: blackthink label-batch <net> <nodes> <hash-MiB> <fresh|retain>\n";
    return 2;
  }
  std::uint64_t nodes = 0, hash = 0;
  auto number = [](std::string_view x, std::uint64_t& v) {
    const auto r = std::from_chars(x.data(), x.data()+x.size(),v);
    return r.ec == std::errc{} && r.ptr == x.data()+x.size();
  };
  const std::string policy = argv[5];
  if (!number(argv[3],nodes) || !nodes || !number(argv[4],hash) || !hash ||
      hash > 4096 || (policy != "fresh" && policy != "retain")) return 2;
  std::string err;
  auto net = bt::nnue::load_file(argv[2],err);
  if (!net) { std::cerr << err << '\n'; return 2; }
  // Search has large heuristic tables; allocate on heap on Windows.
  auto search = std::make_unique<bt::Search>(static_cast<std::size_t>(hash));
  search->ev_.set_network(net);
  search->clear(); // match UCI EvalFile load reset
  bt::Limits lim; lim.nodes = nodes;
  std::string line;
  std::uint64_t previous = 0; bool first = true;
  while (std::getline(std::cin,line)) {
    if (!line.empty() && line.back() == '\r') line.pop_back();
    auto sep = line.find('\t');
    std::uint64_t id;
    bt::Position p;
    if (sep == std::string::npos || !number(std::string_view(line).substr(0,sep),id)
        || (!first && id <= previous) || !p.set_fen(line.substr(sep+1))) {
      std::cerr << "invalid or non-increasing job row\n"; return 3;
    }
    first = false; previous = id;
    if (policy == "fresh") search->clear();
    search->stop = false;
    auto r = search->run(p,{},lim);
    bt::MoveList legal; bt::generate_legal(p,legal);
    bool found = false;
    for (auto m : legal) if (m == r.best) found = true;
    if (!found || r.depth < 1) {
      std::cerr << "no completed legal result for job " << id << '\n'; return 4;
    }
    std::cout << id << '\t' << bt::format_score(r.score) << '\t' << r.depth
              << '\t' << r.best.str() << '\t' << r.nodes << '\n';
  }
  std::cout.flush();
  return std::cin.bad() || !std::cout ? 5 : 0;
}
} // namespace

int main(int argc, char** argv) {
  std::ios::sync_with_stdio(false);
  if (argc > 1 && std::string(argv[1]) == "label-batch") return label_batch(argc,argv);
  if (argc > 1 && std::string(argv[1]) == "bench") {
    std::shared_ptr<const bt::nnue::Network> net;
    if (argc > 3) {  // bench <depth> <network file>: same positions with the NNUE evaluation
      std::string err;
      net = bt::nnue::load_file(argv[3], err);
      if (!net) { std::cerr << err << '\n'; return 1; }
    }
    if (argc > 4 && std::string(argv[4]) == "scalar") bt::nnue::set_simd_enabled(false);  // reference kernels
    bt::bench(std::cout, argc > 2 ? std::atoi(argv[2]) : 5, net);
    return 0;
  }
  bt::Uci uci(std::cout);
  uci.loop(std::cin);
  return 0;
}
