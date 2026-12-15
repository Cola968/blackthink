#include "search.hpp"
#include <iostream>
#include <fstream>
#include <sstream>
#include <algorithm>
using namespace bt;
// Full-window alpha-beta per root move: no TT, no selective pruning,
// no extensions, no qsearch, no histories, only exact alpha-beta cutoffs.
static std::uint64_t nodes=0;
int pure(Position& p, Evaluator& e, int depth, int alpha, int beta, int ply) {
 ++nodes;
 MoveList l; generate_legal(p,l);
 if(l.n==0) return p.in_check() ? -VALUE_MATE+ply : 0;
 if(p.insufficient_material() || p.halfmove>=100) return 0;
 if(depth==0) return e.evaluate(p);
 int best=-VALUE_INF;
 for(Move m:l) {
  Undo u; e.push(p,m); p.make(m,u);
  int score=-pure(p,e,depth-1,-beta,-alpha,ply+1);
  p.unmake(m,u); e.pop();
  best=std::max(best,score); alpha=std::max(alpha,score);
  if(alpha>=beta)break;
 }
 return best;
}
int main(int argc,char** argv){
 if(argc!=4)return 2;
 std::string err; auto net=nnue::load_file(argv[1],err);
 if(!net){std::cerr<<err;return 3;}
 Evaluator e;e.set_network(net);
 std::ifstream in(argv[2]); if(!in)return 4;
 std::cout<<"net\tidx\tmove\traw_child\td1\td2\td3\tnodes_d3\tcheck_child\n";
 std::string line;
 while(std::getline(in,line)){
  std::istringstream is(line);std::string idx,fen;std::getline(is,idx,'\t');std::getline(is,fen,'\t');
  Position p;if(!p.set_fen(fen))return 5;
  e.reset(p); MoveList l;generate_legal(p,l);
  for(Move m:l){
   Undo u;e.push(p,m);p.make(m,u);
   int raw=-e.evaluate(p); int check=p.in_check();
   if(!e.top_matches_refresh(p))return 6;
   int a=-pure(p,e,0,-VALUE_INF,VALUE_INF,1);
   int b=-pure(p,e,1,-VALUE_INF,VALUE_INF,1);
   nodes=0; int c=-pure(p,e,2,-VALUE_INF,VALUE_INF,1);
   std::cout<<argv[3]<<'\t'<<idx<<'\t'<<m.str()<<'\t'<<raw<<'\t'<<a<<'\t'<<b<<'\t'<<c<<'\t'<<nodes<<'\t'<<check<<'\n';
   p.unmake(m,u);e.pop();
  }
 }
}
