#include "evaluator.hpp"
#include <array>
#include <cstring>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>
using namespace bt;
// All combinations exist only as in-memory Evaluators. No export or search.
int main(int argc,char**argv){if(argc!=6)return 2;std::string err;auto base=nnue::load_file(argv[2],err);if(!base||base->hidden!=512||base->arch!=2||base->bucket_scheme!=1)throw std::runtime_error(err);std::vector<std::string> fens;std::ifstream in(argv[1]);std::string s;while(std::getline(in,s))fens.push_back(s);if(fens.size()!=704)return 3;std::ofstream out(argv[5]);out<<"seed\tid\tmask\tstatic_cp\n";Evaluator::set_finny(false);
 for(int seed=1;seed<=2;seed++){auto cand=nnue::load_file(argv[seed+2],err);if(!cand||cand->hidden!=512||cand->arch!=2||cand->bucket_scheme!=1)throw std::runtime_error(err);std::array<Evaluator,16> ev;for(int mask=0;mask<16;mask++){auto net=std::const_pointer_cast<nnue::Network>(nnue::load_file(argv[2],err));if(!net)throw std::runtime_error(err);if(mask&1)std::memcpy(net->l0w.get(),cand->l0w.get(),6144*512*2);if(mask&2)std::memcpy(net->l0b.get(),cand->l0b.get(),512*2);if(mask&4)std::memcpy(net->l1w.get(),cand->l1w.get(),8192*2);if(mask&8)std::memcpy(net->l1b.get(),cand->l1b.get(),8*4);ev[mask].set_network(net);}
  for(int id=0;id<704;id++){Position p;if(!p.set_fen(fens[id]))throw std::runtime_error("FEN");for(int mask=0;mask<16;mask++){ev[mask].reset(p);out<<seed<<'\t'<<id<<'\t'<<mask<<'\t'<<ev[mask].evaluate(p)<<'\n';}}std::cout<<"SEED "<<seed<<" 11264 static evals complete"<<std::endl;
 }return 0;}
