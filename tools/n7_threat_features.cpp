#include "evaluator.hpp"
#include "threat.hpp"
#include <iostream>
#include <sstream>
using namespace bt;
int main(int argc,char**argv){
 if(argc!=2)return 2;
 std::string err;auto net=nnue::load_file(argv[1],err);if(!net){std::cerr<<err;return 3;}
 Evaluator ev;ev.set_network(net);
 std::cout<<"case,base_checksum,static_cp";for(int i=0;i<32;++i)std::cout<<",f"<<i;std::cout<<'\n';
 std::string line;
 while(std::getline(std::cin,line)){
  auto sep=line.find('\t');if(sep==std::string::npos)return 4;
  std::string id=line.substr(0,sep),fen=line.substr(sep+1);if(id.empty()||id.find_first_not_of("0123456789")!=std::string::npos)return 5;
  Position p;if(!p.set_fen(fen))return 6;ev.reset(p);threat::State s;threat::refresh(p,s);
  std::cout<<id<<','<<threat::checksum_hex(net->checksum)<<','<<ev.evaluate(p);
  for(int x:threat::oriented(s,p.side))std::cout<<','<<x;
  std::cout<<'\n';
 }
}
