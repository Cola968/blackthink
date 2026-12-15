#include "search.hpp"
#include "eval.hpp"
#include <algorithm>
#include <iostream>
#include <vector>
#include <array>
#include <sstream>
#include <fstream>
using namespace bt;
struct Audit {
 Evaluator e; std::vector<U64> path; uint64_t nodes=0,cap=2000000; bool abort=false;
 int run(Position& p,int d,int a,int b,int ply){
  if(++nodes>cap){abort=true;return 0;}
  if(ply>=64){abort=true;return 0;}
  bool check=p.in_check();MoveList l;generate_legal(p,l);
  if(!l.n)return check?-VALUE_MATE+ply:0;
  if(p.insufficient_material()||p.halfmove>=100)return 0;
  for(int j=int(path.size())-5;j>=0 && int(path.size())-1-j<=p.halfmove;j-=2)if(path[j]==p.key())return 0;
  const bool all=d>0 || check || p.halfmove==99;
  int best=-VALUE_INF;
  if(!all){best=e.evaluate(p);if(best>=b)return best;a=std::max(a,best);}
  std::array<int,256> ms{};
  for(int i=0;i<l.n;++i){Move m=l.m[i];if(!all&&!m.is_capture()&&!m.is_promo()){ms[i]=-1000000;continue;}int taken=m.flags()==EP_CAPTURE?100:m.is_capture()?PIECE_VALUE[type_of(p.piece_on(m.to()))]:0;ms[i]=taken*16-(m.is_capture()?PIECE_VALUE[type_of(p.piece_on(m.from()))]:0)+(m.is_promo()?10000+PIECE_VALUE[m.promo_type()]:0);}
  for(int i=0;i<l.n;++i){int k=i;for(int j=i+1;j<l.n;++j)if(ms[j]>ms[k])k=j;if(ms[k]==-1000000)break;std::swap(ms[i],ms[k]);std::swap(l.m[i],l.m[k]);Move m=l.m[i];Undo u;e.push(p,m);p.make(m,u);path.push_back(p.key());int v=-run(p,d>0?d-1:0,-b,-a,ply+1);path.pop_back();p.unmake(m,u);e.pop();if(abort)return 0;best=std::max(best,v);a=std::max(a,v);if(a>=b)break;}
  return best;
 }
};
int main(int argc,char**argv){if(argc!=3 && argc!=6)return 2;Audit x;int first=1,last=6;if(argc==6){first=std::stoi(argv[3]);last=std::stoi(argv[4]);x.cap=std::stoull(argv[5]);if(first<1||last<first||last>20||x.cap==0)return 6;}std::string err;auto net=nnue::load_file(argv[1],err);if(!net)return 3;x.e.set_network(net);std::ifstream in(argv[2]);std::cout<<"idx\tmove\tdepth\tstatus\tscore\tnodes\n";std::string line;while(std::getline(in,line)){std::istringstream is(line);std::string idx,fen,mv;std::getline(is,idx,'\t');std::getline(is,fen,'\t');std::getline(is,mv,'\t');Position p;if(!p.set_fen(fen))return 4;Move m=parse_uci_move(p,mv);if(m==Move())return 5;for(int d=first;d<=last;++d){x.nodes=0;x.abort=false;x.e.reset(p);x.path={p.key()};Undo u;x.e.push(p,m);p.make(m,u);x.path.push_back(p.key());int v=-x.run(p,d-1,-VALUE_INF,VALUE_INF,1);p.unmake(m,u);x.e.pop();std::cout<<idx<<'\t'<<mv<<'\t'<<d<<'\t'<<(x.abort?"ABORT":"EXACT")<<'\t'<<v<<'\t'<<x.nodes<<std::endl;if(x.abort)break;}}}
