#include "search.hpp"
#include <algorithm>
#include <chrono>
#include <fstream>
#include <iostream>
#include <memory>
#include <sstream>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>
using namespace bt;
namespace bt {struct SearchTestAccess { static void load(Search&s,const std::shared_ptr<const nnue::Network>&n){s.ev_.set_network(n);} static bool restored(Search&s,const Position&p,const std::vector<U64>&h){return s.pos_.fen()==p.fen()&&s.pos_.key()==p.key()&&s.keys_.size()==h.size()+1&&s.nmp_min_ply_==0;} };}
struct Opening {Position p;std::vector<U64> hist;std::string moves;int id;};
void setup(Search&s,const std::shared_ptr<const nnue::Network>&n){s.params.pawn_hist=1;s.params.cont_hist=1;s.params.capt_hist=1;s.params.bad_capt_order=2;s.params.iir=1;s.params.tt_eval=2;s.params.razor=1;s.params.lmr_adapt=1;s.params.lmr_hist=1;s.params.hist_prune=1;s.params.fut_lmr=1;s.params.singular=1;s.apply_params();SearchTestAccess::load(s,n);}
int main(int argc,char**argv){
 if(argc!=7)return 2;std::ifstream in(argv[1]);std::string err;auto a=nnue::load_file(argv[2],err),b=nnue::load_file(argv[3],err);if(!a||!b||a->hidden!=512||b->hidden!=512||a->arch!=2||b->arch!=2||a->bucket_scheme!=1||b->bucket_scheme!=1)throw std::runtime_error("expected H512 bucketed arch2/3 (mirror supported)");
 std::string prefix=argv[4];int worker=std::stoi(argv[5]),workers=std::stoi(argv[6]);std::vector<Opening> openings;std::set<int> ids;std::set<U64> position_keys;std::string line;
 while(std::getline(in,line)){auto t=line.find('\t'),u=line.find('\t',t+1);if(t==std::string::npos||u==std::string::npos)throw std::runtime_error("panel row");Opening op;op.id=std::stoi(line.substr(0,t));op.moves=line.substr(u+1);std::istringstream ss(op.moves);std::string mv;while(ss>>mv){auto m=parse_uci_move(op.p,mv);if(m==Move())throw std::runtime_error("opening legal");op.hist.push_back(op.p.key());Undo undo;op.p.make(m,undo);}if(op.hist.size()!=12||op.p.fen()!=line.substr(t+1,u-t-1))throw std::runtime_error("opening FEN");if(!ids.insert(op.id).second||!position_keys.insert(op.p.key()).second)throw std::runtime_error("duplicate opening");openings.push_back(op);}
 std::ofstream games(prefix+".games.tsv"),moves(prefix+".moves.tsv");games<<"pair\tcandidate_color\topening\topening_fen\tresult_candidate\ttermination\tplies\tcontrol_nodes\tcandidate_nodes\tmax_node_overrun\tseconds\n";moves<<"pair\tcandidate_color\tply\tfen\tmove\tcandidate\tnodes\tdepth\tscore\n";
 constexpr uint64_t cap=20000;
 for(size_t i=worker;i<openings.size();i+=workers)for(int c=0;c<2;++c){
  Color cand=Color(c);auto ctl=std::make_unique<Search>(64),can=std::make_unique<Search>(64);setup(*ctl,a);setup(*can,b);auto op=openings[i];auto p=op.p;auto hist=op.hist;uint64_t cn=0,tn=0,over=0;int ply=0;std::string result="*",reason="cap";auto t0=std::chrono::steady_clock::now();
  while(true){MoveList leg;generate_legal(p,leg);
   if(!leg.n){if(p.in_check()){result=p.side==cand?"0":"1";reason="mate";}else{result="0.5";reason="stalemate";}break;}
   if(p.insufficient_material()){result="0.5";reason="insufficient";break;}
   if(p.halfmove>=100){result="0.5";reason="50move";break;}
   if(std::count(hist.begin(),hist.end(),p.key())>=2){result="0.5";reason="threefold";break;}
   if(ply>=300)break;
   bool cc=p.side==cand; Search&s=cc?*can:*ctl;Limits lim;lim.nodes=cap;s.stop=false;auto r=s.run(p,hist,lim);
   if(!SearchTestAccess::restored(s,p,hist)||std::find(leg.begin(),leg.end(),r.best)==leg.end()||r.nodes==0)throw std::runtime_error("bad search");
   if(r.nodes>cap)over=std::max(over,r.nodes-cap);if(cc)tn+=r.nodes;else cn+=r.nodes;
   moves<<op.id<<'\t'<<c<<'\t'<<ply<<'\t'<<p.fen()<<'\t'<<r.best.str()<<'\t'<<cc<<'\t'<<r.nodes<<'\t'<<r.depth<<'\t'<<r.score<<'\n';
   hist.push_back(p.key());Undo u;p.make(r.best,u);if(p.key()!=p.compute_key())throw std::runtime_error("key");++ply;
  }
  games<<op.id<<'\t'<<(c==0?"white":"black")<<'\t'<<op.moves<<'\t'<<op.p.fen()<<'\t'<<result<<'\t'<<reason<<'\t'<<ply<<'\t'<<cn<<'\t'<<tn<<'\t'<<over<<'\t'<<std::chrono::duration<double>(std::chrono::steady_clock::now()-t0).count()<<std::endl;moves.flush();std::cout<<"pair "<<op.id<<" color "<<c<<" outcome "<<result<<std::endl;
 }
}
