#include <bits/stdc++.h>
#define private public
#include "search.hpp"
#undef private
#include "see.hpp"
#include <iostream>
using namespace bt;
int main(int argc,char** argv){
 std::string err; auto net=nnue::load_file(argv[1],err);
 if(!net){std::cerr<<err;return 2;}
 auto run=[&](const std::string& fen, const std::string& move){
   Position p; if(!p.set_fen(fen))return;
   Move m=parse_uci_move(p,move); if(m==Move())return;
   Position after=p;Undo u;after.make(m,u);
   bool mate=after.in_check()&&!has_legal_move(after);
   Search s(16);s.params.hist_gravity=1;s.params.futility=1;s.params.see_prune=1;s.apply_params();
   s.ev_.set_network(net);s.pos_=p;s.ev_.reset(p);s.keys_={p.key()};s.root_index_=0;s.limits_.infinite=true;s.prepare_clock(false);
   int eval=s.ev_.evaluate(p);
   int q=s.qsearch(-VALUE_INF,VALUE_INF,0);
   std::cout<<fen<<" | "<<move<<" | mate="<<mate<<" SEE="<<see_value(p,m)<<" eval="<<eval<<" qsearch="<<format_score(q)<<" nodes="<<s.nodes_<<"\n";
 };
 std::string f,m;while(std::getline(std::cin,f)&&std::getline(std::cin,m))run(f,m);
}
