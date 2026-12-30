#include "position.hpp"
#include "movegen.hpp"
#include "see.hpp"
#include <iostream>
#include <fstream>
#include <sstream>
#include <vector>
#include <set>
#include <string>
using namespace bt;
int main(int argc,char**argv){
 if(argc!=2)return 2;
 std::ifstream in(argv[1]);std::string line;long long checks=0,fn=0,fp=0,nonmono=0,values=0;int cases=0;
 while(std::getline(in,line)){
  std::stringstream s(line);std::string fen,u,e,kind;
  std::getline(s,fen,'|');std::getline(s,u,'|');std::getline(s,e,'|');std::getline(s,kind);
  if(kind!="EXACT325"&&kind!="MIRROR325"&&kind!="PROMO_RANDOM")continue;
  Position p;if(!p.set_fen(fen))return 3;Move m=parse_uci_move(p,u);if(m==Move())return 4;
  int ref=std::stoi(e);auto original=p.fen();auto key=p.key();auto pawn=p.pawn_key();auto minor=p.minor_key();
  std::set<int> thresholds={-20000,-10000,-3000,3000,10000,20000,ref-1,ref,ref+1};
  for(int t=-2000;t<=2000;t+=25)thresholds.insert(t);
  bool false_before=false;for(int t:thresholds){bool got=see_ge(p,m,t),want=ref>=t;++checks;if(!got&&want)++fn;if(got&&!want)++fp;if(got&&false_before)++nonmono;false_before|=!got;
   if(p.fen()!=original||p.key()!=key||p.pawn_key()!=pawn||p.minor_key()!=minor)return 5;}
  if(see_value(p,m)!=ref)++values;++cases;
 }
 std::cout<<"{\"cases\":"<<cases<<",\"threshold_checks\":"<<checks<<",\"false_negative\":"<<fn<<",\"false_positive\":"<<fp<<",\"nonmonotone\":"<<nonmono<<",\"value_mismatches\":"<<values<<"}\n";
 return 0;
}
