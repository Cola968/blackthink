#include "movegen.hpp"
#include <iostream>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>
#include <stdexcept>
using namespace bt;
std::vector<std::string> split(std::string s){
 std::vector<std::string> v;std::stringstream ss(s);while(std::getline(ss,s,'\t'))v.push_back(s);return v;
}
int main(int argc,char**argv){
 if(argc!=2)return 2;
 std::ifstream f(argv[1]);std::string line;if(!std::getline(f,line))return 2;
 std::string pair,color;Position p;int idx=-1;unsigned checked=0,games=0;
 while(std::getline(f,line)){
  auto v=split(line);if(v.size()!=9)throw std::runtime_error("row format");
  bool first=v[0]!=pair||v[1]!=color;
  if(first){if(v[2]!="0"||!p.set_fen(v[3]))throw std::runtime_error("start");pair=v[0];color=v[1];idx=0;++games;}
  if(p.fen()!=v[3]||std::stoi(v[2])!=idx++)throw std::runtime_error("position sequence");
  auto m=parse_uci_move(p,v[4]);if(m==Move())throw std::runtime_error("illegal move");
  Undo u;p.make(m,u);if(p.key()!=p.compute_key())throw std::runtime_error("key");++checked;
 }
 std::cout<<"MAX replay validated "<<checked<<" moves across "<<games<<" games\n";
}
