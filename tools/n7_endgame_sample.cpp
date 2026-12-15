#include "kpk.hpp"
#include "kxk.hpp"
#include "search.hpp"
#include <iostream>
#include <random>
#include <memory>
using namespace bt;
std::string fen(int k,int m,int d,bool turn,PieceType t,bool black){
 char b[64];for(char& c:b)c=' ';int flip=black&&t==PAWN?56:0;
 b[k^flip]=black?'k':'K';b[d^flip]=black?'K':'k';
 char ch=t==PAWN?'P':t==QUEEN?'Q':'R';b[m^flip]=black?char(ch-'A'+'a'):ch;
 std::string f;for(int r=7;r>=0;--r){int empty=0;for(int q=0;q<8;++q){char c=b[r*8+q];if(c==' '){++empty;continue;}if(empty){f+=char('0'+empty);empty=0;}f+=c;}if(empty)f+=char('0'+empty);if(r)f+='/';}
 return f+((turn^black)?" w - - 0 1":" b - - 0 1");
}
int main(int argc,char**argv){
 if(argc!=2)return 1;std::string err;auto net=nnue::load_file(argv[1],err);if(!net)return 2;
 auto s=std::make_unique<Search>(128);s->ev_.set_network(net);Limits lim;lim.nodes=25000;
 std::mt19937 rng(20261215);std::cout<<"type\tfen\toptimal_move\twdl\tdistance\told_move\told_wdl\told_distance\tnew_move\tnew_wdl\tnew_distance\n";
 for(auto t:{PAWN,QUEEN,ROOK}){
  int counts[3]={};int total=0;
  while(total<90){
   int k=rng()%64,m=rng()%64,d=rng()%64;bool turn=rng()%2,black=rng()%2;
   auto r=t==PAWN?kpk::query(k,m,d,turn):kxk::query(k,m,d,turn,t);if(!r.valid)continue;
   int wdl=r.win?(turn?1:-1):0;if(counts[wdl+1]>=30)continue;
   Position p;if(!p.set_fen(fen(k,m,d,turn,t,black)))return 3;
   auto pick=[&](std::vector<Move> restricted={}){return t==PAWN?kpk::pick(p,restricted):kxk::pick(p,restricted);};
   auto optimum=pick();if(!optimum.valid)continue;
   s->params.kpk_bitbase=0;s->params.kxk_bitbase=0;s->apply_params();s->clear();s->stop=false;
   auto old=s->run(p,{},lim);auto o=pick({old.best});if(!o.valid)return 4;
   s->params.kpk_bitbase=1;s->params.kxk_bitbase=1;s->apply_params();s->clear();s->stop=false;
   auto fixed=s->run(p,{},lim);auto n=pick({fixed.best});if(!n.valid||n.wdl!=optimum.wdl||(n.wdl&&n.distance!=optimum.distance))return 5;
   ++counts[wdl+1];++total;
   std::cout<<(t==PAWN?"KPK":t==QUEEN?"KQK":"KRK")<<'\t'<<p.fen()<<'\t'<<optimum.move.str()<<'\t'<<optimum.wdl<<'\t'<<optimum.distance<<'\t'<<old.best.str()<<'\t'<<o.wdl<<'\t'<<o.distance<<'\t'<<fixed.best.str()<<'\t'<<n.wdl<<'\t'<<n.distance<<std::endl;
  }
 }
}
