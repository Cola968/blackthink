// Build identically in each isolated worktree. Actual network, scalar or SIMD.
// No timing/strength testing until owner-local resource gate passes.
#include "search.hpp"
#include "nnue.hpp"
#include <chrono>
#include <cstdlib>
#include <iostream>
using namespace bt;
int main(int argc,char**argv){
  if(argc!=4){std::cerr<<"usage: trace NET scalar|simd DEPTH\n";return 2;}
  const std::string mode=argv[2];
  const int depth=std::atoi(argv[3]);
  if((mode!="scalar"&&mode!="simd")||depth<1||depth>12)return 2;
  if(mode=="simd"&&!nnue::avx2_supported()){std::cerr<<"SIMD unavailable\n";return 2;}
  nnue::set_simd_enabled(mode=="simd");
  std::string error;auto net=nnue::load_file(argv[1],error);
  if(!net){std::cerr<<error<<"\n";return 2;}
  const char* fens[]={
    Position::START_FEN,
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
    "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
    "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
    "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
    "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3",
    "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1",
    "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1",
    "4k3/P7/8/8/8/8/7p/4K3 w - - 0 1",
    "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"};
  using Clock=std::chrono::steady_clock;
  std::uint64_t nodes=0;Clock::duration elapsed{};
  for(auto f:fens){
    Position p;p.set_fen(f);Search search;search.ev_.set_network(net);
    Limits lim;lim.depth=depth;
    auto begin=Clock::now();auto r=search.run(p,{},lim);elapsed+=Clock::now()-begin;
    if(r.best==Move()||!r.nodes)return 2;
    nodes+=r.nodes;std::cout<<"TRACE "<<f<<" "<<r.depth<<" "<<r.nodes<<" "<<r.score<<" "<<r.best.str();
    for(auto m:r.pv)std::cout<<" "<<m.str();
    std::cout<<"\n";
  }
  std::cout<<"NPS "<<nodes/std::chrono::duration<double>(elapsed).count()<<"\n";
}
