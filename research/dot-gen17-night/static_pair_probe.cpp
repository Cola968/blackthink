#include "search.hpp"
#include <iostream>
#include <string>
#include <sstream>
using namespace bt;
int main(int argc,char**argv){
 if(argc!=3)return 2;
 std::string err; auto a=nnue::load_file(argv[1],err);auto b=nnue::load_file(argv[2],err);
 if(!a||!b)return 3;
 Evaluator ea,eb;ea.set_network(a);eb.set_network(b);
 std::string line;while(std::getline(std::cin,line)){
  std::istringstream is(line);unsigned long long id;if(!(is>>id))return 4;
  std::string fen;std::getline(is>>std::ws,fen);Position p;if(!p.set_fen(fen))return 5;
  ea.reset(p);eb.reset(p);std::cout<<id<<"\t"<<ea.evaluate(p)<<"\t"<<eb.evaluate(p)<<std::endl;
 }
}
