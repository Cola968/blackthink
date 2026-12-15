#include "threat.hpp"
#include "movegen.hpp"
#include "evaluator.hpp"
#include <iostream>
#include <random>
#include <fstream>
#include <filesystem>
#include <algorithm>
using namespace bt;
namespace {
U64 reference(const Position& p,int pc){
 U64 out=0,b=p.pieces(color_of(pc),type_of(pc));
 auto t=type_of(pc);
 while(b){int s=__builtin_ctzll(b);b&=b-1;
  for(int q=0;q<64;++q){int df=q%8-s%8,dr=q/8-s/8;if(!df&&!dr)continue;
   int x=std::abs(df),y=std::abs(dr);
   bool hit=false;
   if(t==PAWN)hit=x==1&&dr==(color_of(pc)==WHITE?1:-1);
   else if(t==KNIGHT)hit=x*y==2;
   else if(t==KING)hit=std::max(x,y)==1;
   else {
    bool diag=x==y,orth=!x||!y;
    if((diag&&(t==BISHOP||t==QUEEN))||(orth&&(t==ROOK||t==QUEEN))){
     hit=true;int sf=(df>0)-(df<0),sr=(dr>0)-(dr<0);
     for(int f=s%8+sf,r=s/8+sr;f!=q%8||r!=q/8;f+=sf,r+=sr)
       if(p.piece_on(r*8+f)!=NO_PIECE){hit=false;break;}
    }
   }
   if(hit)out|=U64(1)<<q;
  }
 }
 return out;
}
size_t checked=0;
bool verify(const Position& p,threat::State& parent, const threat::State* previous){
 threat::refresh(p,parent,previous);threat::State full;threat::refresh(p,full);
 if(parent.features!=full.features||parent.attacks!=full.attacks){std::cerr<<"delta mismatch "<<p.fen()<<'\n';return false;}
 for(int c=0;c<2;++c){U64 all=0;for(int t=0;t<6;++t){int pc=c*6+t;
  if(full.attacks[pc]!=reference(p,pc)){std::cerr<<"attack mismatch "<<pc<<" "<<p.fen()<<'\n';return false;}
  all|=full.attacks[pc];}
  for(int q=0;q<64;++q)if(bool(all&(U64(1)<<q))!=p.attacked(q,Color(c))){std::cerr<<"Position attack mismatch "<<p.fen()<<'\n';return false;}
 }
 auto a=threat::oriented(full,WHITE),b=threat::oriented(full,BLACK);
 if(threat::probe_score(a)!=-threat::probe_score(b))return false;
 ++checked;return true;
}
}
int main(int argc,char**argv){
 std::shared_ptr<const nnue::Network> net;
 if(argc>1){std::string err;net=nnue::load_file(argv[1],err);if(!net)return 1;}
 std::mt19937 rng(20261215);
 for(int game=0;game<120;++game){
  Position p;
  if(game%4==1&&!p.set_fen("r3k2r/ppp2ppp/8/3pP3/8/8/PPP2PPP/R3K2R w KQkq d6 0 1"))return 2;
  if(game%4==2&&!p.set_fen("1r2k3/P6p/8/8/8/8/p6P/4K2R w - - 0 1"))return 2;
  if(game%4==3&&!p.set_fen("4k3/3q4/1b1p4/3Pp3/1B1P4/4R3/8/4K3 b - - 0 1"))return 2;
  threat::State s; if(!verify(p,s,nullptr))return 3;
  Evaluator ev;if(net){ev.set_network(net);ev.set_threat(1);ev.reset(p);}
  for(int ply=0;ply<100;++ply){
   if(net){Evaluator fresh;fresh.set_network(net);fresh.set_threat(1);fresh.reset(p);
    if(ev.evaluate(p)!=fresh.evaluate(p)||!ev.top_matches_refresh(p))return 4;}
   MoveList moves;generate_legal(p,moves);if(!moves.n)break;
   // Check every initial fixture move, including promotions, ep and castling.
   if(ply==0){for(auto m:moves){auto child=p;Undo u;child.make(m,u);threat::State c;if(!verify(child,c,&s))return 5;}}
   if(ply%9==0&&!p.in_check()){auto child=p;Undo u;child.make_null(u);threat::State z;if(!verify(child,z,&s)||z.features!=s.features)return 6;
    if(net){ev.push_null();Evaluator fresh;fresh.set_network(net);fresh.set_threat(1);fresh.reset(child);if(ev.evaluate(child)!=fresh.evaluate(child))return 7;ev.pop();}}
   auto m=moves.m[rng()%moves.n];auto prev=p;Undo u;if(net)ev.push(p,m);p.make(m,u);threat::State next;
   if(!verify(p,next,&s))return 8;
   if(ply%4==0){p.unmake(m,u);if(net)ev.pop();threat::State restored;if(!verify(p,restored,&next)||p.key()!=prev.key()||restored.features!=s.features)return 9;
    if(net)ev.push(p,m);p.make(m,u);}
   s=next;
  }
 }
 // Validate integer kernel and base-network binding independently of chess training.
 threat::Model model;model.weights[0][0]=8;model.output[0]=16;model.output_bias=-64;
 threat::Features f{};f[0]=3;if(model.infer(f)!=5)return 10;
 auto path=std::filesystem::temp_directory_path()/("bt-threat-"+std::to_string(rng())+".txt");
 {std::ofstream o(path);o<<"BTTHREAT1 "<<threat::checksum_hex(model.base_checksum)<<" 32 8\n";for(int j=0;j<8;++j){o<<model.bias[j]<<" "<<model.output[j];for(int w:model.weights[j])o<<" "<<w;o<<"\n";}o<<model.output_bias<<"\n";}
 std::string err;auto loaded=threat::load(path.string(),model.base_checksum,err);auto wrong=model.base_checksum;wrong[0]=1;
 if(!loaded||loaded->infer(f)!=5||threat::load(path.string(),wrong,err))return 11;
 std::filesystem::remove(path);
 if(net){
  model.base_checksum=net->checksum;auto ptr=std::make_shared<threat::Model>(model);
  Position p;if(!p.set_fen("4k3/3q4/1b1p4/3Pp3/1B1P4/4R3/8/4K3 b - - 0 1"))return 12;
  Evaluator ev;ev.set_network(net);ev.reset(p);int base=ev.evaluate(p);ev.set_threat(2,ptr);
  threat::State st;threat::refresh(p,st);
  if(ev.threat_mode()!=2||ev.evaluate(p)!=std::clamp(base+model.infer(threat::oriented(st,p.side)),-nnue::EVAL_LIMIT,nnue::EVAL_LIMIT))return 13;
  ev.set_network(nullptr);if(ev.threat_mode()!=0)return 14;
 }
 std::cout<<"PASS "<<checked<<" independent move/attack/delta checks, including special moves, null, unmake, model parser and integer arithmetic\n";
}
