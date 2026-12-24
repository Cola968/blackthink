#define main selfplay_program_main
#include "selfplay_equalgame_scout_realized.cpp"
#undef main
#include <cassert>
int main(){
 auto play=[](Game&g,const char*s){auto m=parse_uci_move(g.pos,s);assert(m!=Move());g.play(m);};
 Game g; for(auto s:{"g1f3","g8f6","f3g1","f6g8","g1f3","g8f6","f3g1"}) play(g,s);
 assert(!g.over()); play(g,"f6g8");assert(g.over()&&g.reason=="threefold");
 Game q; assert(q.pos.set_fen("8/8/8/3k4/8/5K2/4R3/8 w - - 99 50"));q.keys={tkey(q.pos)};assert(!q.over());play(q,"e2e3");assert(q.over()&&q.reason=="50");
 Game m;for(auto s:{"f2f3","e7e5","g2g4","d8h4"}) play(m,s);assert(m.over()&&m.reason=="checkmate");
 std::puts("PASS: no prospective claims; actual threefold/50, checkmate");
}
