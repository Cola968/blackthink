#include "search.hpp"
#include <iostream>
#include <fstream>
#include <sstream>
#include <memory>
#include <string>
using namespace bt;
// Each input: idx, fen, old move, original PV reply, independent reply, completed root depth.
int main(int argc,char** argv){
 if(argc!=4)return 2;
 std::string err;auto net=nnue::load_file(argv[1],err);if(!net){std::cerr<<err;return 3;}
 auto s=std::make_unique<Search>(128);s->ev_.set_network(net);
 std::ifstream in(argv[3]);if(!in)return 4;
 std::cout<<"net\tidx\told\tarm\tforced\tbest\tdepth\tscore\tnodes\tpv\n";
 std::string l;
 while(std::getline(in,l)){
  std::istringstream is(l);std::string idx,fen,old,bt,sf,d;
  for(auto p:{&idx,&fen,&old,&bt,&sf,&d})std::getline(is,*p,'\t');
  Position p;if(!p.set_fen(fen))return 5;
  Move m=parse_uci_move(p,old);if(m==Move())return 6;
  std::vector<U64> history={p.key()};Undo u;p.make(m,u);
  auto run=[&](std::string arm,std::string force){
   s->clear();s->stop=false;Limits lim;lim.depth=std::stoi(d)-1;lim.nodes=2000000;lim.move_overhead=0;
   if(!force.empty()){Move f=parse_uci_move(p,force);if(f==Move())throw std::runtime_error("illegal reply");lim.searchmoves={f};}
   auto r=s->run(p,history,lim);
   std::cout<<argv[2]<<'\t'<<idx<<'\t'<<old<<'\t'<<arm<<'\t'<<force<<'\t'<<r.best.str()<<'\t'<<r.depth<<'\t'<<r.score<<'\t'<<r.nodes<<'\t';
   for(Move m:r.pv)std::cout<<m.str()<<' ';std::cout<<'\n';
  };
  run("free","");run("force_bt",bt);run("force_reference",sf);
 }
}
