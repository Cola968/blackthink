#include <bits/stdc++.h>
#define private public
#include "search.hpp"
#undef private
#include <iostream>
using namespace bt;
int main(int argc,char** argv){
 std::string err; auto net=nnue::load_file(argv[1],err);
 if(!net){std::cerr<<err;return 2;}
 auto run=[&](const std::string& fen,int depth,int rfp,int nmp){
   Position p; if(!p.set_fen(fen))return;
   MoveList l;generate_legal(p,l);int mate=0,zeroing=0;
   for(int i=0;i<l.n;i++){Position a=p;Undo u;a.make(l.m[i],u);mate+=a.in_check()&&!has_legal_move(a);zeroing+=a.halfmove==0;}
   Search s(16);s.params.hist_gravity=1;s.params.rfp_max_depth=rfp;s.params.diag_no_nmp=nmp;s.apply_params();
   s.ev_.set_network(net);s.pos_=p;s.ev_.reset(p);s.keys_={p.key()};s.root_index_=0;s.limits_.infinite=true;s.prepare_clock(false);
   int eval=s.ev_.evaluate(p);
   int score=s.negamax(depth,99,100,1);
   std::cout<<fen<<" | depth="<<depth<<" RFPmax="<<rfp<<" NoNMP="<<nmp<<" legal="<<l.n<<" mates="<<mate<<" zeroing="<<zeroing<<" eval="<<eval<<" score="<<format_score(score)<<" nodes="<<s.nodes_<<"\n";
 };
 for (const char* f:{"7k/8/8/8/8/8/R7/K7 w - - 99 50","7k/8/8/8/8/8/R7/K7 w - - 98 50","7k/8/8/8/8/8/R7/K7 w - - 0 1","8/8/8/8/4b3/4r3/R4k2/K7 b - - 97 143"}){
   run(f,2,6,0); run(f,2,0,0);run(f,7,0,0);run(f,7,0,1);
 }
}
