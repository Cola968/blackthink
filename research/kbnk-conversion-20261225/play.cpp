#define main oracle_unused_main
#include "retro.cpp"
#undef main
#include "search.hpp"
#include <sstream>
using namespace bt;
namespace bt { struct SearchTestAccess { static void set(Search&s,const std::shared_ptr<const nnue::Network>&n){s.ev_.set_network(n);} }; }
S get_state(const Position&p){return {p.king_sq(WHITE),p.king_sq(BLACK),__builtin_ctzll(p.pieces(WHITE,BISHOP)),__builtin_ctzll(p.pieces(WHITE,KNIGHT)),int(p.side)};}
void init_sym(){
 std::fill(aid,aid+64,-1);
 for(int z=0;z<8;z++)for(int s=0;s<64;s++){int a=x(s),b=y(s);if(z&1)std::swap(a,b);if(z&2)a=7-a;if(z&4)b=7-b;sym[z][s]=a+8*b;}
 for(int s=0;s<64;s++){int mn=64;for(int z=0;z<8;z++)mn=std::min(mn,sym[z][s]);if(mn==s){aid[s]=amin.size();amin.push_back(s);}for(int z=0;z<8;z++)if(sym[z][s]==mn)trans[s].push_back(z);}
 if(amin.size()!=10)throw std::runtime_error("canonical kings");
}
void setup(Search&s){s.params.pawn_hist=1;s.params.cont_hist=1;s.params.capt_hist=1;s.params.bad_capt_order=2;s.params.iir=1;s.params.tt_eval=2;s.params.razor=1;s.params.lmr_adapt=1;s.params.lmr_hist=1;s.params.hist_prune=1;s.params.fut_lmr=1;s.params.singular=1;s.apply_params();}
std::vector<std::string> split(std::string l){std::vector<std::string> a;std::stringstream ss(l);std::string t;while(std::getline(ss,t,'\t'))a.push_back(t);return a;}
int main(int argc,char**argv){
 if(argc!=2)return 2;init_sym();std::ifstream table("TABLE.i16",std::ios::binary);std::vector<int16_t>d(2*amin.size()*64*64*64);table.read(reinterpret_cast<char*>(d.data()),d.size()*sizeof(int16_t));if(!table||table.peek()!=EOF)throw std::runtime_error("table size");
 std::string err;auto net=nnue::load_file(argv[1],err);if(!net||net->hidden!=512||net->arch!=2)throw std::runtime_error(err);
 std::ifstream in("ORACLE.tsv");std::string line;std::getline(in,line);std::vector<std::pair<std::string,int>>panel;
 while(std::getline(in,line)){auto a=split(line);if(a[1]=="0"&&std::stoi(a[3])>=45)panel.emplace_back(a[2],std::stoi(a[3]));}
 if(panel.size()!=12)throw std::runtime_error("hard panel count "+std::to_string(panel.size()));
 std::ofstream g("GAMES.tsv"),raw("MOVES.tsv");g<<"id\tbudget\topening_fen\tinitial_dtm\ttermination\tplies\tactual_nodes\n";raw<<"id\tbudget\tply\tfen\tstm\tcurrent_dtm\tmove\tchild_dtm\tnodes\tdepth\tcp\n";
 for(int i=0;i<int(panel.size());i++)for(int budget:{10000,100000}){
  Position p;if(!p.set_fen(panel[i].first)||d[canon(get_state(p))]!=panel[i].second)throw std::runtime_error("FEN");
  Search s(64);setup(s);SearchTestAccess::set(s,net);std::vector<U64>hist;uint64_t total=0;int ply=0;std::string term;std::vector<Edge> om;
  for(;;){
   MoveList legal;generate_legal(p,legal);
   if(!legal.n){term=p.in_check()?"mate":"stalemate";break;}
   if(p.insufficient_material()){term="minor_capture";break;}
   if(p.halfmove>=100){term="rule50";break;}
   if(std::count(hist.begin(),hist.end(),p.key())>=2){term="threefold";break;}
   int cur=d[canon(get_state(p))];if(cur<0){term="theoretical_draw";break;}
   moves(get_state(p),om);std::vector<std::string> a,b;
   for(auto e:om)a.push_back(sq(e.from)+sq(e.to));for(auto m:legal)b.push_back(m.str());std::sort(a.begin(),a.end());std::sort(b.begin(),b.end());if(a!=b)throw std::runtime_error("legal set");
   Move chosen;int nodes=0,depth=0,cp=0,child=-2;
   if(p.side==WHITE){
    Limits lim;lim.nodes=budget;s.stop=false;auto r=s.run(p,hist,lim);
    if(r.nodes>uint64_t(budget)||r.depth<=0)throw std::runtime_error("actual budget or depth");chosen=r.best;nodes=r.nodes;depth=r.depth;cp=r.score;total+=r.nodes;
   }else{
    int best=-100;std::string mv;for(auto e:om){int v=e.dst<0?-1:d[e.dst];std::string m=sq(e.from)+sq(e.to);if(v>best||(v==best&&m<mv)){best=v;mv=m;}}
    if(best!=cur-1)throw std::runtime_error("defense DTM");chosen=parse_uci_move(p,mv);
   }
   if(std::find(legal.begin(),legal.end(),chosen)==legal.end())throw std::runtime_error("illegal chosen move");
   for(auto e:om)if(sq(e.from)+sq(e.to)==chosen.str())child=e.dst<0?-1:d[e.dst];
   if(child==-2)throw std::runtime_error("child missing");
   raw<<i<<'\t'<<budget<<'\t'<<ply<<'\t'<<p.fen()<<'\t'<<p.side<<'\t'<<cur<<'\t'<<chosen.str()<<'\t'<<child<<'\t'<<nodes<<'\t'<<depth<<'\t'<<cp<<'\n';
   hist.push_back(p.key());Undo u;p.make(chosen,u);++ply;
   if(ply>100)throw std::runtime_error("rule50 not triggered");
  }
  g<<i<<'\t'<<budget<<'\t'<<panel[i].first<<'\t'<<panel[i].second<<'\t'<<term<<'\t'<<ply<<'\t'<<total<<std::endl;raw.flush();std::cout<<i<<' '<<budget<<' '<<term<<' '<<ply<<std::endl;
 }
}
