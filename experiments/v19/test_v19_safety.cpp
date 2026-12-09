#include "search.hpp"
#include <iostream>
using namespace bt;
int main(int argc,char** argv){
 if(argc!=2)return 1;
 std::string err; auto net=nnue::load_file(argv[1],err);if(!net)return 1;
 const char* fens[]={
 "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
 "8/8/3k4/1p6/1P6/3K4/8/7R w - - 75 1",
 "8/8/3k4/1p6/1P6/3K4/8/7R w - - 95 1",
 "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 99 1",
 "7k/6Q1/6K1/8/8/8/8/8 b - - 100 1",
 "8/8/8/3k4/3p4/3P4/3K4/8 w - - 75 1",
 "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
 "3bk3/3p1p2/4r3/7Q/2B5/8/8/K3R3 b - - 0 1"};
 Evaluator::set_verify(true);int checks=0;
 for(int mask:{1,2,4,7}){
  auto s=std::make_unique<Search>(4);
  s->params.iir_depth=(mask&1)?5:0;s->params.fail_low_move=bool(mask&2);s->params.late_quiet_prune=bool(mask&4);s->ev_.set_network(net);
  for(auto f:fens){
   Position p;if(!p.set_fen(f))return 2;
   Limits lim;lim.depth=7;s->stop=false;auto r=s->run(p,{},lim);
   MoveList l;generate_legal(p,l);
   if(l.n && parse_uci_move(p,r.best.str())!=r.best)return 3;
   if(!l.n && r.best!=Move())return 4;
   if(f==fens[3] && (r.best.str()!="d1d8" || r.score<VALUE_MATE_BOUND))return 5;
   Position q=p;for(auto m:r.pv){if(parse_uci_move(q,m.str())!=m)return 6;Undo u;q.make(m,u);}
   if(s->ev_.depth()!=0||Evaluator::verify_mismatches())return 7;
   s->stop=false;lim.nodes=2000;lim.depth=15;auto rs=s->run(p,{},lim);
   if(l.n && parse_uci_move(p,rs.best.str())!=rs.best)return 8;
   if(Evaluator::verify_mismatches()||s->ev_.depth())return 9;
   ++checks;
  }
 }
 std::cout<<checks<<" position/option combinations, legal PV, mate at halfmove 99, terminal, node-limit unwind; NNUE mismatches="<<Evaluator::verify_mismatches()<<"\n";
}
