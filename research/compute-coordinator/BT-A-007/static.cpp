#include "evaluator.hpp"
#include <array>
#include <iostream>
#include <fstream>
#include <stdexcept>
using namespace bt;
int main(int argc,char**argv){if(argc!=6)return 2;std::string err;std::array<std::shared_ptr<const nnue::Network>,3> n;for(int i=0;i<3;i++){n[i]=nnue::load_file(argv[i+2],err);if(!n[i]||n[i]->hidden!=512||n[i]->arch!=2||n[i]->bucket_scheme!=1)throw std::runtime_error(err);}std::ifstream in(argv[1]);std::ofstream out(argv[5]);out<<"id\tbucket\tgen13\tb500_s1\tb500_s2\n";std::string line;int i=0;while(std::getline(in,line)){Position p;if(!p.set_fen(line))throw std::runtime_error("FEN");out<<i<<'\t'<<nnue::output_bucket(p,n[0]->bucket_scheme);for(auto net:n){Evaluator e;e.set_network(net);e.reset(p);out<<'\t'<<e.evaluate(p);}out<<'\n';++i;}return i==704?0:3;}
