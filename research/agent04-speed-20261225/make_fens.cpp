#include "position.hpp"
#include "movegen.hpp"
#include <iostream>
#include <random>
#include <array>
#include <set>
#include <vector>
#include <string>
using namespace bt;
int main(){
 std::mt19937_64 rng(202612251939ULL);std::array<std::vector<std::string>,3> out;std::set<U64>keys;
 for(int g=0;g<160;++g){
  Position p;
  for(int ply=0;ply<100;++ply){
   MoveList m;generate_legal(p,m);if(!m.n||p.halfmove>=100||p.insufficient_material())break;
   int pc=__builtin_popcountll(p.occupied());
   int phase=ply>=10&&ply<=24&&pc>=28?0:ply>=30&&pc>16&&pc<28?1:ply>=50&&pc>=8&&pc<=16?2:-1;
   if(phase>=0&&out[phase].size()<6&&m.n>=8&&!p.in_check()&&keys.insert(p.key()).second){out[phase].push_back(p.fen());break;}
   Move ch=m.m[rng()%m.n];if(rng()%3!=0){MoveList caps;for(Move v:m)if(v.is_capture()||v.is_promo())caps.add(v);if(caps.n)ch=caps.m[rng()%caps.n];}Undo u;p.make(ch,u);
  }
  if(out[0].size()==6&&out[1].size()==6&&out[2].size()==6)break;
 }
 if(out[0].size()!=6||out[1].size()!=6||out[2].size()!=6)return 2;
 const char* labels[]={"opening","mid","end"};int n=0;
 std::cout<<"[\n";for(int i=0;i<3;++i)for(auto&f:out[i]){if(n)std::cout<<",\n";std::cout<<"  {\"id\":"<<n++<<",\"phase\":\""<<labels[i]<<"\",\"fen\":\""<<f<<"\"}";}std::cout<<"\n]\n";
}
