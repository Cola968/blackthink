#include "movegen.hpp"
#include <iostream>
#include <unordered_map>
using namespace bt;
int main(){
 Position p; std::unordered_map<U64,int> history;
 std::string line;
 while(std::getline(std::cin,line)){
  if(line.starts_with("fen ")){if(!p.set_fen(line.substr(4)))return 1;history.clear();history[p.key()]=1;}
  else if(line.starts_with("move ")){auto m=parse_uci_move(p,line.substr(5));if(m==Move()){std::cout<<"illegal"<<std::endl;continue;}Undo u;p.make(m,u);++history[p.key()];}
  else return 1;
  MoveList l;generate_legal(p,l);
  if(l.n==0)std::cout<<(p.in_check()?(p.side==WHITE?"0-1":"1-0"):"1/2-1/2");
  else if(history[p.key()]>=3||p.halfmove>=100||p.insufficient_material())std::cout<<"1/2-1/2";
  else std::cout<<"*";
  std::cout<<" "<<p.fen()<<std::endl;
 }
}
