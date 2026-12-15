#include "search.hpp"
#include "see.hpp"
#include <iostream>
#include <fstream>
#include <sstream>
#include <memory>
#include <set>
#include <tuple>
using namespace bt;
struct Site { U64 key; unsigned move; bool operator<(const Site& o)const {return std::tie(key,move)<std::tie(o.key,o.move);} };
static Site site(const Position& p,Move m){return {p.key(),m.v};}
int main(int argc,char** argv){
 if(argc!=6){std::cerr<<"usage: net case.tsv main|q root|forced output-prefix\n";return 2;}
 std::string err; auto net=nnue::load_file(argv[1],err); if(!net){std::cerr<<err;return 3;}
 auto s=std::make_unique<Search>(128);s->ev_.set_network(net);
 std::ifstream in(argv[2]);std::string line,idx,fen,ref,old,dep;std::getline(in,line);std::istringstream is(line);
 for(auto v:{&idx,&fen,&ref,&old,&dep})std::getline(is,*v,'\t');
 Position p;if(!p.set_fen(fen))return 4;
 const bool main=std::string(argv[3])=="main",forced=std::string(argv[4])=="forced";
 std::string pre=argv[5];std::ofstream trace(pre+"-events.tsv"),res(pre+"-runs.tsv");
 trace<<"arm\tnodes\tkey\tmove\traw\tdepth\tply\talpha\tbeta\tsee\tcheck\tfen\n";
 res<<"arm\tallowed\tblocked\tkey\tmove_raw\tbest\tdepth\tscore\tnodes\tpv\n";
 std::set<Site> a,b;std::vector<Site> order_a,order_b;
 auto run=[&](std::string arm,const std::set<Site>& allow,const std::set<Site>& block,std::set<Site>* seen,bool all){
  s->clear();s->stop=false;s->params=SearchParams{};s->apply_params();
  auto visit=[&](const Position& q,Move m,int depth,int ply,int alpha,int beta,std::uint64_t n){
   auto st=site(q,m);if(seen){if(seen->insert(st).second)(seen==&a?order_a:order_b).push_back(st);Position child=q;Undo u;child.make(m,u);trace<<arm<<'\t'<<n<<'\t'<<st.key<<'\t'<<m.str()<<'\t'<<st.move<<'\t'<<depth<<'\t'<<ply<<'\t'<<alpha<<'\t'<<beta<<'\t'<<see_value(q,m)<<'\t'<<child.in_check()<<'\t'<<q.fen()<<'\n';}
   return (all||allow.count(st))&&!block.count(st);
  };
  if(main)s->diag_mainsee_visit=visit;
  else s->diag_qsee_any_visit=visit;
  Limits lim;lim.nodes=forced?2000000:25000;lim.move_overhead=0;if(forced){lim.depth=std::stoi(dep);lim.searchmoves={parse_uci_move(p,ref)};}
  auto r=s->run(p,{},lim);
  auto st=allow.size()==1?*allow.begin():block.size()==1?*block.begin():Site{};
  res<<arm<<'\t'<<allow.size()<<'\t'<<block.size()<<'\t'<<st.key<<'\t'<<st.move<<'\t'<<r.best.str()<<'\t'<<r.depth<<'\t'<<r.score<<'\t'<<r.nodes<<'\t';
  for(auto m:r.pv)res<<m.str()<<' ';res<<std::endl;return r;
 };
 auto base=run("base",{}, {},&a,false);
 auto full=run("all_see",{}, {},&b,true);
 std::cerr<<idx<<" base "<<base.best.str()<<" "<<base.score<<" full "<<full.best.str()<<" "<<full.score<<" sites "<<a.size()<<" "<<b.size()<<"\n";
 // Delta debugging over the exact sites reached by all-SEE-off. A complete
 // whitelist must reproduce the all-off run before any reduction is interpreted.
 auto accept=[&](const SearchResult& r){return forced?r.depth==base.depth && r.score>254:r.best.str()==ref;};
 auto allset=run("allset",b,{},nullptr,false);
 if(allset.best!=full.best||allset.depth!=full.depth||allset.score!=full.score||allset.nodes!=full.nodes||!accept(allset))return 7;
 std::vector<Site> cur=order_b;
 int attempts=0;std::size_t n=2;
 // Test complementary chunks, adjust granularity only when required. Rechecking
 // each result is crucial because selective search is non-monotone.
 while(cur.size()>1 && attempts<240){
   bool reduced=false;
   for(std::size_t part=0;part<n && attempts<240;++part){
     std::size_t lo=part*cur.size()/n,hi=(part+1)*cur.size()/n;
     if(lo==hi)continue;
     std::vector<Site> trial;trial.reserve(cur.size()-(hi-lo));
     for(std::size_t j=0;j<cur.size();++j)if(j<lo||j>=hi)trial.push_back(cur[j]);
     std::set<Site> allowed(trial.begin(),trial.end());
     auto r=run("ddmin_"+std::to_string(++attempts),allowed,{},nullptr,false);
     if(accept(r)){cur=std::move(trial);n=std::max<std::size_t>(2,n-1);reduced=true;break;}
   }
   if(!reduced){if(n>=cur.size())break;n=std::min(cur.size(),n*2);}
 }
 std::set<Site> final(cur.begin(),cur.end());
 auto witness=run("final_set",final,{},nullptr,false);if(!accept(witness))return 8;
 std::ofstream out(pre+"-witness.tsv");out<<"key\tmove_raw\n";for(auto st:cur)out<<st.key<<'\t'<<st.move<<'\n';
 if(cur.size()<=64)for(auto st:cur){auto trial=final;trial.erase(st);run("drop_one",trial,{},nullptr,false);}
 // Test this exact set in an unrestricted original-budget search for the forced case.
 if(forced){
   s->clear();s->stop=false;s->params=SearchParams{};s->apply_params();
   auto cb=[&](const Position& q,Move m,int,int,int,int,std::uint64_t){return final.count(site(q,m))!=0;};
   if(main)s->diag_mainsee_visit=cb;else s->diag_qsee_any_visit=cb;
   Limits lim;lim.nodes=25000;lim.move_overhead=0;auto r=s->run(p,{},lim);
   res<<"free_final_set\t"<<final.size()<<"\t0\t0\t0\t"<<r.best.str()<<'\t'<<r.depth<<'\t'<<r.score<<'\t'<<r.nodes<<'\t';for(auto m:r.pv)res<<m.str()<<' ';res<<std::endl;
 }
 std::cerr<<"ddmin final "<<cur.size()<<" sites after "<<attempts<<" trials\n";
}
