// Compare fixed-node search traces and timing for deterministic untrained A2 fixtures.
#include "nnue_testutil.hpp"
#include "search.hpp"
#include "position.hpp"
#include <chrono>
#include <cstdlib>
#include <iostream>

using namespace bt;
static nnue::Network make_kb(int hidden, std::uint64_t seed, std::uint32_t scheme, std::uint32_t act = 1) {
  using namespace nnue;
  testutil::Rng r(seed);
  Network n;
  n.hidden = hidden; n.arch = 2; n.num_features = NUM_FEATURES_KB; n.bucket_scheme = scheme; n.activation = act;
  n.l0w = aligned_array<std::int16_t>(std::size_t(NUM_FEATURES_KB) * hidden);
  n.l0b = aligned_array<std::int16_t>(hidden);
  n.l1w = aligned_array<std::int16_t>(std::size_t(BUCKETS) * n.l1_inputs());
  n.l1b = aligned_array<std::int32_t>(BUCKETS);
  for (std::size_t i = 0; i < std::size_t(NUM_FEATURES_KB) * hidden; ++i) n.l0w[i] = std::int16_t(r.range(-120, 120));
  for (int i = 0; i < hidden; ++i) n.l0b[i] = std::int16_t(r.range(-120, 120));
  for (std::size_t i = 0; i < std::size_t(BUCKETS) * n.l1_inputs(); ++i) n.l1w[i] = std::int16_t(r.range(-90, 90));
  for (int k = 0; k < BUCKETS; ++k) n.l1b[k] = r.range(-3000000, 3000000);
  for (auto& b : n.provenance) b = std::uint8_t(r.next());
  return n;
}



int main(int argc, char** argv) {
  const int node_limit=argc>1?std::atoi(argv[1]):10000;
  const int reps=argc>2?std::atoi(argv[2]):2;
  const char* fens[]={
    Position::START_FEN,
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
    "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
    "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
    "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1",
    "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1",
    "4k3/P7/8/8/8/8/7p/4K3 w - - 0 1",
    "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"
  };
  using clock=std::chrono::steady_clock;
  for (int H:{128,256,512}) for (unsigned act:{1u,2u}) {
    auto net=std::make_shared<nnue::Network>(make_kb(H,7633+H+act,1,act));
    // Keep untrained test values small to avoid pathological aspiration searches.
    for(int k=0;k<nnue::BUCKETS;++k) net->l1b[k]/=100;
    for(int k=0;k<nnue::BUCKETS*net->l1_inputs();++k) net->l1w[k]/=8;
    std::uint64_t nodes=0;
    auto elapsed=clock::duration::zero();
    for (int rep=0;rep<reps;++rep) for (auto f:fens) {
      Position p;p.set_fen(f);Search search; search.ev_.set_network(net);
      Limits lim;lim.depth=20;lim.nodes=node_limit;
      const auto begin=clock::now();
      auto res=search.run(p,{},lim);
      elapsed+=clock::now()-begin;nodes+=res.nodes;
      if(rep==0){
        std::cout<<"TRACE "<<H<<" "<<act<<" "<<f<<" "<<res.nodes<<" "<<res.depth<<" "<<res.score<<" "<<res.best.str();
        for(auto m:res.pv) std::cout<<" "<<m.str();
        std::cout<<" "<<search.ev_.refreshes()<<" "<<search.ev_.finny_hits()<<"\n";
      }
    }
    const auto secs=std::chrono::duration<double>(elapsed).count();
    std::cout<<"RATE "<<H<<" "<<act<<" "<<nodes<<" "<<secs<<" "<<nodes/secs<<"\n";
  }
}
