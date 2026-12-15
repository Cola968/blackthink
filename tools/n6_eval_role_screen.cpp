#include "search.hpp"
#include <fstream>
#include <iostream>
#include <memory>
#include <sstream>
#include <chrono>
#include <string>
using namespace bt;
int main(int argc, char** argv) {
  if(argc != 7) { std::cerr << "usage: screen primary alt mode suite.tsv nodes arm\n"; return 2; }
  std::string err;
  auto primary=nnue::load_file(argv[1],err);
  if(!primary){std::cerr<<err;return 3;}
  auto alt=nnue::load_file(argv[2],err);
  if(!alt){std::cerr<<err;return 3;}
  auto s=std::make_unique<Search>(128);
  s->diag_eval_role=std::stoi(argv[3]);
  if(s->diag_eval_role<0 || s->diag_eval_role>2 || s->params.corr_hist){return 4;}
  s->ev_.set_network(primary);
  s->diag_alt_ev_.set_network(alt);
  std::ifstream input(argv[4]); if(!input) return 5;
  Limits l; l.nodes=std::stoull(argv[5]); l.move_overhead=0;
  std::cout<<"arm\tidx\tmove\tdepth\tscore\tnodes\tmicroseconds\n";
  std::string line;
  while(std::getline(input,line)) {
    std::istringstream is(line);std::string idx,fen;
    std::getline(is,idx,'\t');std::getline(is,fen,'\t');
    Position p; if(!p.set_fen(fen)) {std::cerr<<"invalid fen "<<idx;return 6;}
    s->clear(); s->stop=false;
    const auto t=std::chrono::steady_clock::now();
    auto r=s->run(p,{},l);
    const auto us=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-t).count();
    MoveList legal;generate_legal(p,legal);
    bool ok=false;for(Move m:legal) if(m==r.best) ok=true;
    if(!ok || !r.depth) {std::cerr<<"invalid result "<<idx;return 7;}
    std::cout<<argv[6]<<'\t'<<idx<<'\t'<<r.best.str()<<'\t'<<r.depth<<'\t'<<r.score<<'\t'<<r.nodes<<'\t'<<us<<std::endl;
  }
}
