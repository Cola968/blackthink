#include "evaluator.hpp"
#include "position.hpp"
#include "movegen.hpp"
#include <iostream>
using namespace bt;
int main(int argc,char**argv){
 if(argc!=2)return 2;
 std::string err;auto net=nnue::load_file(argv[1],err);if(!net){std::cerr<<err;return 3;}
 Evaluator normal,probe;normal.set_network(net);probe.set_network(net);probe.set_pawn_classical(2);
 // Isolated switching and promotion transition; no fitting on benchmark FENs.
 Position p;if(!p.set_fen("8/P7/8/8/8/8/7p/K5k1 w - - 0 1"))return 4;
 normal.reset(p);probe.reset(p);
 if(probe.evaluate(p)!=bt::evaluate(p)||!probe.top_matches_refresh(p))return 5;
 Move m=parse_uci_move(p,"a7a8q");if(m==Move())return 6;
 Undo u;normal.push(p,m);probe.push(p,m);p.make(m,u);
 if(probe.evaluate(p)!=normal.evaluate(p)||!probe.top_matches_refresh(p))return 7;
 p.unmake(m,u);normal.pop();probe.pop();
 if(probe.evaluate(p)!=bt::evaluate(p)||!probe.top_matches_refresh(p))return 8;
 // A minor-piece position must be unaffected.
 if(!p.set_fen("7k/8/8/8/8/4B3/P7/K7 w - - 0 1"))return 9;
 normal.reset(p);probe.reset(p);
 if(probe.evaluate(p)!=normal.evaluate(p))return 10;
 probe.set_pawn_classical(0);
 if(probe.evaluate(p)!=normal.evaluate(p))return 11;
 probe.set_pawn_classical(2);
 if(!p.set_fen("7k/8/8/8/8/8/P7/K7 w - - 0 1"))return 12;
 normal.reset(p);probe.reset(p);
 if(probe.pawn_classical_applies(p)||probe.evaluate(p)!=normal.evaluate(p))return 13;
 if(!p.set_fen("7k/pppp4/8/8/8/8/PPPP4/K7 w - - 0 1"))return 14;
 normal.reset(p);probe.reset(p);
 if(probe.pawn_classical_applies(p)||probe.evaluate(p)!=normal.evaluate(p))return 15;
 probe.set_pawn_classical(1);
 if(!probe.pawn_classical_applies(p)||probe.evaluate(p)!=bt::evaluate(p))return 16;
 std::cout<<"PASS pawn fallback, promotion, rollback, accumulator parity, minor position and toggle\n";
}
