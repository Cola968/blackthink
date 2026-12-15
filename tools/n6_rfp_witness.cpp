#include "search.hpp"
#include <iostream>
#include <fstream>
#include <sstream>
#include <memory>
#include <set>
#include <tuple>
using namespace bt;
struct Site { U64 key; int depth, alpha,beta; bool operator<(const Site& o)const {return std::tie(key,depth,alpha,beta)<std::tie(o.key,o.depth,o.alpha,o.beta);} };
int main(int argc,char** argv){
 if(argc!=5){std::cerr<<"usage: net case.tsv root|forced output-prefix\n";return 2;}
 std::string err; auto net=nnue::load_file(argv[1],err); if(!net){std::cerr<<err;return 3;}
 auto s=std::make_unique<Search>(128);s->ev_.set_network(net);
 std::ifstream in(argv[2]);std::string line,idx,fen,ref,oldA,oldB;std::getline(in,line);std::istringstream is(line);
 for(auto v:{&idx,&fen,&ref,&oldA,&oldB})std::getline(is,*v,'\t');
 Position p;if(!p.set_fen(fen))return 4;
 const bool forced=std::string(argv[3])=="forced";
 std::string pre=argv[4];std::ofstream trace(pre+"-events.tsv"),res(pre+"-runs.tsv");
 trace<<"arm\tnodes\tkey\tdepth\talpha\tbeta\tstatic\tret\tply\tfen\n";
 res<<"arm\tkey\tsite_depth\talpha\tbeta\tbest\tdepth\tscore\tnodes\tpv\n";
 std::set<Site> a,b;
 auto run=[&](std::string arm,const std::set<Site>& allow,const std::set<Site>& block, std::set<Site>* seen, bool all){
  s->clear();s->stop=false;s->params=SearchParams{};s->apply_params();
  s->diag_rfp_visit=[&](const Position& q,int d,int alpha,int beta,int ev,int ret,int ply,std::uint64_t n){
   Site st{q.key(),d,alpha,beta};if(seen){seen->insert(st);trace<<arm<<'\t'<<n<<'\t'<<st.key<<'\t'<<d<<'\t'<<alpha<<'\t'<<beta<<'\t'<<ev<<'\t'<<ret<<'\t'<<ply<<'\t'<<q.fen()<<'\n';}
   return (all||allow.count(st))&&!block.count(st);
  };
  Limits lim;lim.nodes=forced?2000000:25000;lim.move_overhead=0;if(forced){lim.depth=idx=="466"?7:9;lim.searchmoves={parse_uci_move(p,idx=="466"?ref:oldB)};}
  auto r=s->run(p,{},lim);
  auto st=allow.size()==1?*allow.begin():block.size()==1?*block.begin():Site{};
  res<<arm<<'\t'<<st.key<<'\t'<<st.depth<<'\t'<<st.alpha<<'\t'<<st.beta<<'\t'<<r.best.str()<<'\t'<<r.depth<<'\t'<<r.score<<'\t'<<r.nodes<<'\t';
  for(auto m:r.pv)res<<m.str()<<' ';res<<std::endl;return r;
 };
 auto base=run("base",{}, {},&a,false);
 auto full=run("no_rfp",{}, {},&b,true);
 std::cerr<<"base "<<base.best.str()<<" "<<base.score<<" full "<<full.best.str()<<" "<<full.score<<" sites "<<a.size()<<" "<<b.size()<<"\n";
 for(const auto& st:a)run("skip_one",{st},{},nullptr,false);
 // Only probe the all-off counterfactual if the baseline changed at all.
 if(base.score!=full.score || base.best!=full.best)for(const auto& st:b)run("restore_one",{},{st},nullptr,true);
}
