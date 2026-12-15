#include "search.hpp"
#include <iostream>
#include <fstream>
#include <sstream>
#include <chrono>
#include <memory>
using namespace bt;
int main(int argc,char**argv){
 if(argc!=5)return 2;
 std::string err;auto net=nnue::load_file(argv[1],err);if(!net){std::cerr<<err;return 3;}
 auto s=std::make_unique<Search>(128);s->ev_.set_network(net);std::string arm=argv[2];if(arm=="probe")s->ev_.set_threat(1);else if(arm!="off"){auto m=threat::load(arm,net->checksum,err);if(!m){std::cerr<<err;return 7;}s->ev_.set_threat(2,m);}
 std::ifstream in(argv[3]);if(!in)return 4;
 Limits lim;lim.move_overhead=0;std::string mode=argv[4];if(mode=="12ms")lim.movetime=12;else lim.nodes=std::stoull(mode);
 std::cout<<"idx\tmove\tdepth\tscore\tnodes\tus\n";
 std::string l;
 while(std::getline(in,l)){
   std::istringstream is(l);std::string idx,fen;std::getline(is,idx,'\t');std::getline(is,fen,'\t');
   Position p;if(!p.set_fen(fen))return 5;
   s->clear();s->stop=false;
   auto start=std::chrono::steady_clock::now();auto r=s->run(p,{},lim);
   auto us=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-start).count();
   MoveList legal;generate_legal(p,legal);bool ok=false;for(Move m:legal)if(m==r.best)ok=true;
   if(!ok)return 6;
   std::cout<<idx<<'\t'<<r.best.str()<<'\t'<<r.depth<<'\t'<<r.score<<'\t'<<r.nodes<<'\t'<<us<<std::endl;
 }
}
