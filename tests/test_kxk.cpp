#include "kxk.hpp"
#include "movegen.hpp"
#include "search.hpp"
#include <iostream>
using namespace bt;
std::string fen(int k,int m,int d,bool strong,PieceType type,bool black){
 char b[64];for(char& c:b)c=' ';b[k]=black?'k':'K';b[d]=black?'K':'k';b[m]=type==QUEEN?(black?'q':'Q'):(black?'r':'R');
 std::string f;for(int r=7;r>=0;--r){int empty=0;for(int q=0;q<8;++q){char c=b[r*8+q];if(c==' '){++empty;continue;}if(empty){f+=char('0'+empty);empty=0;}f+=c;}if(empty)f+=char('0'+empty);if(r)f+='/';}
 return f+((strong^black)?" w - - 0 1":" b - - 0 1");
}
int main(){
 kxk::initialize();
 for(auto t:{QUEEN,ROOK}){
  auto stats=kxk::stats(t);
  std::cout<<(t==QUEEN?"KQK":"KRK")<<" valid "<<stats.valid<<" wins "<<stats.wins<<" max DTM "<<stats.max_distance<<"\n";
  if(stats.max_distance!=(t==QUEEN?20:32))return 1;
  size_t tested=0,terminal=0;
  for(int m=0;m<64;++m)for(int k=0;k<64;++k)for(int d=0;d<64;++d)for(int turn=0;turn<2;++turn){
   auto q=kxk::query(k,m,d,turn,t);if(!q.valid)continue;
   for(bool black:{false,true}){
    Position p;if(!p.set_fen(fen(k,m,d,turn,t,black)))return 2;
    auto r=kxk::probe(p);if(!r.valid||r.win!=q.win||r.distance!=q.distance)return 3;
    MoveList moves;generate_legal(p,moves);auto a=kxk::pick(p);int want=q.win?(turn?1:-1):0;
    if(!moves.n){++terminal;if(a.valid||q.win!=p.in_check()||(q.win&&q.distance!=0))return 4;continue;}
    bool legal=false;for(auto m:moves)if(m==a.move)legal=true;
    if(!a.valid||!legal||a.wdl!=want||(q.win&&a.distance!=q.distance)){std::cerr<<p.fen()<<" got "<<a.wdl<<" "<<a.distance<<" want "<<want<<" "<<q.distance<<"\n";return 5;}
    ++tested;
   }
  }
  std::cout<<"checked both colors "<<tested<<" legal root choices, "<<terminal<<" terminal\n";
 }
 Position p;if(!p.set_fen("7k/8/5KQ1/8/8/8/8/8 w - - 0 1"))return 6;
 auto a=kxk::pick(p);if(!a.valid||a.wdl!=1||a.distance!=1)return 7;
 auto s=std::make_unique<Search>(1);s->params.kxk_bitbase=1;s->apply_params();Limits lim;lim.nodes=1;
 auto r=s->run(p,{},lim);if(r.best!=a.move||r.score!=VALUE_MATE-1)return 8;
 // Near 50-move limit: no false commitment to a win that needs more time.
 if(!p.set_fen("7k/8/5KQ1/8/8/8/8/8 w - - 99 1")||kxk::pick(p).valid)return 9;
 std::cout<<"PASS exhaustive KQK/KRK root WDL, DTM, legal moves, mates, stalemates and color symmetry\n";
}
