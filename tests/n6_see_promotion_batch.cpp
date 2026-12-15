#include "see.hpp"
#include "movegen.hpp"
#include <iostream>
#include <string>
using namespace bt;
int main(){std::string l;while(std::getline(std::cin,l)){auto i=l.find('\t');Position p;if(!p.set_fen(l.substr(0,i)))return 2;Move m=parse_uci_move(p,l.substr(i+1));if(m==Move())return 3;std::cout<<see_value(p,m)<<'\n';}}
