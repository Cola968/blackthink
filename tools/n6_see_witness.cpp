#include "search.hpp"
#include "see.hpp"
#include <iostream>
#include <fstream>
#include <sstream>
#include <memory>
#include <unordered_set>
#include <set>
#include <tuple>
using namespace bt;
struct Site { U64 key; unsigned move; bool operator<(const Site& o)const {return std::tie(key,move)<std::tie(o.key,o.move);} };
static Site site(const Position& p,Move m){return {p.key(),m.v};}
int main(int argc,char** argv){
 if(argc!=5){std::cerr<<"usage: net case.tsv root|forced output-prefix\n";return 2;}
 std::string err; auto net=nnue::load_file(argv[1],err); if(!net){std::cerr<<err;return 3;}
 auto s=std::make_unique<Search>(128);s->ev_.set_network(net);
 std::ifstream in(argv[2]);std::string line,idx,fen,ref,oldA,oldB;std::getline(in,line);std::istringstream is(line);
 for(auto v:{&idx,&fen,&ref,&oldA,&oldB})std::getline(is,*v,'\t');
 Position p;if(!p.set_fen(fen))return 4;
 const bool forced=std::string(argv[3])=="forced";
 std::string pre=argv[4];std::ofstream trace(pre+"-events.tsv"),res(pre+"-runs.tsv");
 trace<<"arm\tnodes\tkey\tmove\traw\tply\talpha\tbeta\tstand\tsee\tfen\n";
 res<<"arm\tkey\tmove_raw\tbest\tdepth\tscore\tnodes\tpv\n";
 std::set<Site> a,b;
 auto run=[&](std::string arm,const std::set<Site>& allow,const std::set<Site>& block, std::set<Site>* seen, bool all){
  s->clear();s->stop=false;s->params=SearchParams{};s->apply_params();s->diag_qsee_checks=false;
  s->diag_qsee_visit=[&](const Position& q,Move m,int ply,int alpha,int beta,int stand,std::uint64_t n){
   auto st=site(q,m);if(seen){seen->insert(st);trace<<arm<<'\t'<<n<<'\t'<<st.key<<'\t'<<m.str()<<'\t'<<st.move<<'\t'<<ply<<'\t'<<alpha<<'\t'<<beta<<'\t'<<stand<<'\t'<<see_value(q,m)<<'\t'<<q.fen()<<'\n';}
   return (all||allow.count(st))&&!block.count(st);
  };
  Limits lim;lim.nodes=forced?2000000:25000;lim.move_overhead=0;if(forced){lim.depth=7;lim.searchmoves={parse_uci_move(p,ref)};}
  auto r=s->run(p,{},lim);
  auto st=allow.size()==1?*allow.begin():block.size()==1?*block.begin():Site{};
  res<<arm<<'\t'<<st.key<<'\t'<<st.move<<'\t'<<r.best.str()<<'\t'<<r.depth<<'\t'<<r.score<<'\t'<<r.nodes<<'\t';
  for(auto m:r.pv)res<<m.str()<<' ';res<<std::endl;return r;
 };
 auto base=run("base",{}, {},&a,false);
 auto full=run("qchecks",{}, {},&b,true);
 std::cerr<<"base "<<base.best.str()<<" "<<base.score<<" full "<<full.best.str()<<" "<<full.score<<" sites "<<a.size()<<" "<<b.size()<<"\n";
 // Single-site inclusion from exact baseline and single-site exclusion from qchecks.
 for(const auto& st:a)run("include_one",{st},{},nullptr,false);
 for(const auto& st:b)run("exclude_one",{},{st},nullptr,true);
}
