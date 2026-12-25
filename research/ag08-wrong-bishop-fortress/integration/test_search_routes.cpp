// Prepared for the later exclusive linked build. Syntax-only now; DO NOT run
// while another heavy job owns the host. This exercises search, unlike test_gate.
#include "search.hpp"
#include <cassert>
#include <iostream>
#include <memory>
#ifndef BT_WRONG_BISHOP_DIAGNOSTICS
#error test requires matching diagnostics macro on every translation unit
#endif
namespace bt {
struct SearchTestAccess {
  static std::unique_ptr<Search> setup(const std::string& fen) {
    auto s=std::make_unique<Search>(1);assert(s->pos_.set_fen(fen));
    s->params.wrong_bishop_rook_draw=1;s->ev_.reset(s->pos_);
    s->keys_.push_back(s->pos_.key());s->root_index_=0;s->stop=false;
    return s;
  }
  static int direct(Search& s,bool q) {
    return q?s.qsearch(-VALUE_INF,VALUE_INF,1):s.negamax(1,-VALUE_INF,VALUE_INF,1);
  }
  static std::uint64_t hits(const Search& s) { return s.wrong_bishop_main_hits_+s.wrong_bishop_q_hits_; }
  static void test() {
    const std::string pos="7k/8/8/8/7P/8/8/KB6 b - - 0 1";
    for(bool q:{false,true}) {
      auto s=setup(pos);assert(direct(*s,q)==0 && hits(*s)==1);
      assert(q?s->wrong_bishop_q_hits_==1:s->wrong_bishop_main_hits_==1);
      TTEntry e;assert(!s->tt.probe(s->pos_.key(),std::uint8_t(s->pos_.halfmove),e));
      s=setup("7k/8/8/8/7P/8/8/KB6 b - - 100 1");
      assert(direct(*s,q)==0 && hits(*s)==0); // Rule50 precedes fortress
      s=setup("7k/6Q1/6K1/8/8/8/8/8 b - - 100 1");
      assert(direct(*s,q)==-VALUE_MATE+1 && hits(*s)==0); // mate precedes Rule50
      s=setup("7k/7P/7K/8/6B1/8/8/8 b - - 0 1");
      assert(direct(*s,q)==0 && hits(*s)==0); // real stalemate not counted as activation
      s=setup(pos);for(const char* u:{"h8g8","a1a2","g8h8","a2a1"}) {
        Move m=parse_uci_move(s->pos_,u);assert(!(m==Move()));Undo undo;s->pos_.make(m,undo);s->keys_.push_back(s->pos_.key());
      }
      s->ev_.reset(s->pos_);assert(s->is_repetition());assert(direct(*s,q)==0 && hits(*s)==0);
    }
    auto s=setup(pos);int score=123;
    assert(!s->try_wrong_bishop_draw(0,false,false,false,score)&&score==123);
    s->limits_.searchmoves.push_back(Move(63,62,QUIET));
    assert(!s->try_wrong_bishop_draw(1,false,false,true,score));s->limits_.searchmoves.clear();
    s->limits_.mate=2;assert(!s->try_wrong_bishop_draw(1,false,false,true,score));s->limits_.mate=0;
    s->after_null_[1]=true;assert(!s->try_wrong_bishop_draw(3,false,false,true,score));s->after_null_[1]=false;
    s->excluded_[1]=Move(63,62,QUIET);assert(!s->try_wrong_bishop_draw(3,false,false,true,score));s->excluded_[1]=Move();
    assert(!s->try_wrong_bishop_draw(3,false,true,true,score));assert(hits(*s)==0);
    assert(s->try_wrong_bishop_draw(3,false,false,true,score)&&score==0&&hits(*s)==1);
  }
};
}
int main(){bt::SearchTestAccess::test();std::cout<<"PASS actual route/terminal/TT contract\n";}
