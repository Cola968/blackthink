#include "search.hpp"
#include <thread>
#include <atomic>
#include <iostream>
using namespace bt;
int main(int argc,char** argv){
  if(argc!=2)return 2;
  TranspositionTable table(1);
  table.set_concurrent(true);
  std::atomic<int> bad{0};
  std::vector<std::thread> workers;
  for(unsigned id=0;id<8;++id) workers.emplace_back([&,id] {
    for(unsigned i=0;i<20000;++i){
      // All keys collide in one cluster. Exact key determines payload.
      unsigned x=id*20000+i;
      U64 key=U64(x+1)<<20;
      int score=int(x%30001)-15000;
      table.store(key,Move(),score,int(x%100),BOUND_EXACT);
      TTEntry e;
      if(table.probe(key,e) && (e.key!=key || e.score!=score || e.depth!=int(x%100) || e.bound!=BOUND_EXACT))++bad;
    }
  });
  for(auto& t:workers)t.join();
  table.set_concurrent(false);
  if(bad)return 1;
  std::cout<<"160000 contended store/probe attempts, zero mismatches\n";
  std::string err;auto net=nnue::load_file(argv[1],err);
  if(!net)return 2;
  Position p;
  for(int n:{1,4,8}) {
    auto s=std::make_unique<Search>();
    s->threads=n; s->ev_.set_network(net);
    Limits l;l.depth=8;auto r=s->run(p,{},l);
    MoveList moves;generate_legal(p,moves);bool legal=false;for(auto m:moves)legal|=m==r.best;
    if(!legal)return 1;
    std::cout<<n<<" threads, "<<r.best.str()<<", "<<r.nodes<<" total nodes\n";
  }
}
