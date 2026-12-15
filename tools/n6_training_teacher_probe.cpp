#include "search.hpp"
#include <iostream>
#include <fstream>
#include <sstream>
#include <memory>
#include <string>
using namespace bt;
// Hypothetical labels, NOT reconstruction of actual 25M teacher binary, TT or game histories.
// Evaluate each child independently as the teacher's own side-to-move root.
int main(int argc,char** argv){
 if(argc!=3)return 2;
 std::string err;auto net=nnue::load_file(argv[1],err);if(!net){std::cerr<<err;return 3;}
 auto s=std::make_unique<Search>(128);s->ev_.set_network(net);
 std::ifstream in(argv[2]);if(!in)return 4;
 std::cout<<"idx\trole\tmove\tchild_fen\tbudget\tchild_label\tparent_value\tbest\tdepth\tnodes\n";
 std::string line;
 while(std::getline(in,line)){
  std::istringstream is(line);std::string idx,fen,good,bad;for(auto v:{&idx,&fen,&good,&bad})std::getline(is,*v,'\t');
  Position p;if(!p.set_fen(fen))return 5;
  for(auto [role,mv]:std::vector<std::pair<std::string,std::string>>{{"good",good},{"bad",bad}}){
   Position child=p;Move m=parse_uci_move(child,mv);if(m==Move())return 6;Undo u;child.make(m,u);
   if(!has_legal_move(child))return 7;
   for(int budget:{7000,20000,40000,100000}){
    s->clear();s->stop=false;s->params=SearchParams{};s->apply_params();Limits lim;lim.nodes=budget;lim.move_overhead=0;
    auto r=s->run(child,{p.key()},lim);
    std::cout<<idx<<'\t'<<role<<'\t'<<mv<<'\t'<<child.fen()<<'\t'<<budget<<'\t'<<r.score<<'\t'<<-r.score<<'\t'<<r.best.str()<<'\t'<<r.depth<<'\t'<<r.nodes<<std::endl;
   }
  }
 }
}
