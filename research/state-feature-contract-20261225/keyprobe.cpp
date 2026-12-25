#include "position.hpp"
#include "movegen.hpp"
#include "tt.hpp"
#include <fstream>
#include <sstream>
#include <iostream>
#include <stdexcept>
using namespace bt;
int main(){
 std::ifstream in("PANEL.tsv");std::ofstream o("KEYS.tsv");o<<"id\tkey_equal\thm_a\thm_b\tprobe_a\tprobe_b\n";std::string l;
 while(std::getline(in,l)){
  std::stringstream ss(l);std::string id,a,b;std::getline(ss,id,'\t');std::getline(ss,a,'\t');std::getline(ss,b,'\t');
  Position p,q;if(!p.set_fen(a)||!q.set_fen(b))throw std::runtime_error("fen");
  if(p.key()!=p.compute_key()||q.key()!=q.compute_key())throw std::runtime_error("key");
  MoveList legal;generate_legal(p,legal);if(!legal.n)throw std::runtime_error("terminal");
  TranspositionTable tt(1);tt.store(p.key(),p.halfmove,*legal.begin(),123,4,BOUND_EXACT);TTEntry e1,e2;
  bool pa=tt.probe(p.key(),p.halfmove,e1),pb=tt.probe(q.key(),q.halfmove,e2);
  if(!pa||e1.score!=123)throw std::runtime_error("own probe");if(pb&&e2.score!=123)throw std::runtime_error("cross probe");
  o<<id<<'\t'<<(p.key()==q.key())<<'\t'<<p.halfmove<<'\t'<<q.halfmove<<'\t'<<pa<<'\t'<<pb<<'\n';
 }
}
