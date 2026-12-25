#include "search.hpp"
#include <iostream>
using namespace bt;
int main(int argc,char**argv){ std::string err; auto net=nnue::load_file(argv[1],err); if(!net){std::cerr<<err;return 2;} const char* fens[]={"rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1","r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1","8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1","r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1","rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 0 1","r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 1"}; int mode=atoi(argv[2]); int nodes=atoi(argv[3]); for(int i=0;i<6;i++){Position p; if(!p.set_fen(fens[i]))return 3; Search s(64); s.ev_.set_network(net); Limits lim;lim.nodes=nodes;
#ifdef BT_AG03_QTT_DIAG
s.params.qtt_keep_deep=mode;tt_qkeep_reset();
#endif
auto r=s.run(p,{},lim); std::cout<<i<<" "<<r.best.str()<<" "<<r.score<<" "<<r.depth<<" "<<r.nodes;
for(auto m:r.pv)std::cout<<" "<<m.str();
#ifdef BT_AG03_QTT_DIAG
std::cout<<" | "<<tt_qkeep_rejections();
#endif
std::cout<<std::endl;}}