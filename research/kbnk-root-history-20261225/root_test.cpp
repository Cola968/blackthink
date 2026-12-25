#include "kbnk_root.hpp"
#include <iostream>
#include <stdexcept>
using namespace bt;
void ck(bool ok){if(!ok)throw std::runtime_error("KBNK guard failed");}
int main(int argc,char**argv){
 if(argc!=2)return 2;KbnkRoot k;Position p;ck(p.set_fen("2k4B/8/8/8/6N1/8/3K4/8 w - - 0 1"));int dtm;
 ck(k.best(p,{},dtm)==Move());ck(k.load(argv[1]));ck(k.loaded());
 auto f=p.fen();auto m=k.best(p,{},dtm);ck(m!=Move()&&dtm==53&&p.fen()==f);
 ck(p.set_fen("2k4B/8/8/8/6N1/8/3K4/8 w - - 48 1"));ck(k.best(p,{},dtm)==Move());
 ck(p.set_fen("2k4B/8/8/8/6N1/8/3K4/8 w - - 47 1"));ck(k.best(p,{},dtm)!=Move()&&dtm==53);
 ck(p.set_fen(f));ck(k.best(p,{p.key(),p.key()},dtm)!=Move()); // halfmove0: duplicates entirely before irreversible capture.
 ck(p.set_fen("2k4B/8/8/8/6N1/8/3K4/8 w - - 2 1"));
 ck(k.best(p,{U64(7),U64(7),U64(8),U64(9)},dtm)!=Move()); // duplicates outside reversible tail
 ck(k.best(p,{U64(7),U64(8),U64(9),U64(9)},dtm)==Move()); // duplicate inside reversible tail
 ck(k.best(p,{U64(9),U64(9)},dtm)==Move());
 ck(k.best(p,{U64(9)},dtm)!=Move()); // only known tail from FEN
 ck(p.set_fen(f));
 ck(p.set_fen("2k4B/8/8/8/6N1/8/3K4/8 b - - 0 1"));ck(k.best(p,{},dtm)==Move());
 ck(p.set_fen(Position::START_FEN));ck(k.best(p,{},dtm)==Move());
 ck(!k.load("not-existing-table.invalid"));ck(!k.loaded());ck(k.load(argv[1])&&k.loaded());ck(k.load("")&&!k.loaded());
 std::cout<<"KBNK root guard checks passed\n";
}
