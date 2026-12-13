#include <stdexcept>
#include <iostream>
#include <memory>
#include <sstream>
#define private public
#include "search.hpp"
#undef private
#include "eval.hpp"

using namespace bt;
static int checks = 0;
static void check(bool result, const char* message) {
  ++checks;
  if (!result) throw std::runtime_error(message);
}
static void setup(Search& s, const char* fen) {
  s.clear();
  check(s.pos_.set_fen(fen), "invalid FEN");
  s.apply_params();
  s.ev_.reset(s.pos_);
  s.keys_ = {s.pos_.key()};
  s.limits_.infinite = true;
  s.prepare_clock(false);
  s.start_tp_ = std::chrono::steady_clock::now();
  s.stop = false;
  s.nmp_min_ply_ = 0;
  s.double_extensions_ = 0;
}
int main() {
  try {
    auto owner=std::make_unique<Search>(1);
    auto& s=*owner;
    check(s.corr_cont2_.empty(), "inactive correction table not allocated");
    s.params.corr_hist=s.params.corr_cont2=1; s.apply_params();
    check(s.corr_cont2_.size()==12*64*12*64, "active table allocated");
    s.params.corr_hist=s.params.corr_cont2=0;
    check(s.params.corr_limit == 64 && s.params.cont4 == 0 &&
          s.params.corr_keys_v2 == 0 && s.params.corr_reliable == 0 && s.params.singular_double == 0 &&
          s.params.counter_move == 0 && s.params.post_lmr == 0, "experimental defaults");
    constexpr auto a = "k7/8/8/8/8/8/8/4K1BN w - - 0 1";
    constexpr auto b = "k7/8/8/8/8/8/8/4K2N w - - 0 1";
    setup(s, a); const auto old_a=s.correction_minor_index();
    setup(s, b); const auto old_b=s.correction_minor_index();
    check(old_a == old_b, "old minor hash aliases bishop g1 with knight h1");
    s.params.corr_keys_v2=1;
    setup(s,a); const auto new_a=s.correction_minor_index();
    setup(s,b); const auto new_b=s.correction_minor_index();
    check(new_a != new_b, "V2 distinguishes the alias");
    s.corr_minor_[WHITE][new_b]=123;
    s.params.corr_keys_v2=0; s.apply_params();
    check(s.corr_minor_[WHITE][new_b]==0, "switching key schema invalidates old minor history");
    // A lower bound below the already corrected estimate cannot justify
    // decreasing that estimate; analogously for upper bounds.
    check(s.informative_correction_bound(BOUND_LOWER,20,0,50), "legacy lower-bound update");
    s.params.corr_bound_safe=1;
    check(!s.informative_correction_bound(BOUND_LOWER,20,0,50), "reject misleading lower bound");
    check(!s.informative_correction_bound(BOUND_UPPER,-20,0,-50), "reject misleading upper bound");
    check(s.informative_correction_bound(BOUND_LOWER,60,0,50), "accept stronger lower bound");
    check(s.informative_correction_bound(BOUND_UPPER,-60,0,-50), "accept stronger upper bound");
    check(s.informative_correction_bound(BOUND_EXACT,0,0,50), "exact bound remains informative");
    setup(s,"r5k1/8/8/8/8/8/8/R5K1 w - - 0 1");
    s.params.corr_hist=1;
    s.params.corr_limit=127;
    for (int i=0;i<200;++i) s.update_correction(0,10000,20);
    const int corr=s.correction(0);
    check(corr==s.correction(0,s.correction_keys()), "cached key read parity");
    check(corr>64 && corr<=127, "wide positive correction fits int16");
    for (int i=0;i<200;++i) s.update_correction(0,-10000,20);
    check(s.correction(0)<-64 && s.correction(0)>=-127,"wide negative correction fits int16");
    s.params.corr_limit=64;
    check(s.correction(0)==-64,"live range change clamps correction");
    const int raw=s.ev_.evaluate(s.pos_);
    s.params.corr_qsearch=0;
    check(s.qsearch(-2001,-2000,0)==raw,"legacy qsearch stand pat");
    s.params.corr_qsearch=1;
    check(s.qsearch(-2001,-2000,0)==raw-64,"optional corrected qsearch stand pat");
    // CR07: one optional reliability policy; old sample weights stay exact
    // when it is off. Test actual accumulator updates, not only helper output.
    s.params.corr_reliable=0;
    check(s.correction_sample_weight(BOUND_UPPER,2,1)==3,"legacy weight");
    s.params.corr_reliable=1;
    s.params.corr_bound_safe=0;
    check(!s.informative_correction_bound(BOUND_LOWER,20,0,50),"reliable policy compares corrected lower");
    check(!s.informative_correction_bound(BOUND_UPPER,-20,0,-50),"reliable policy compares corrected upper");
    s.after_null_[1]=false; s.prior_red_[1]=0;
    check(s.correction_sample_weight(BOUND_EXACT,2,1)==0,"shallow sample skipped");
    check(s.correction_sample_weight(BOUND_EXACT,7,1)==8,"exact deep feedback");
    check(s.correction_sample_weight(BOUND_LOWER,7,1)==4,"lower bound discounted");
    check(s.correction_sample_weight(BOUND_UPPER,7,1)==4,"upper bound discounted");
    s.prior_red_[1]=2;
    check(s.correction_sample_weight(BOUND_LOWER,7,1)==2,"reduced bound discounted twice");
    check(s.correction_sample_weight(BOUND_EXACT,7,1)==4,"reduced exact discounted");
    s.after_null_[1]=true;
    check(s.correction_sample_weight(BOUND_EXACT,7,1)==0,"direct null child cannot train");
    s.after_null_[1]=false; s.prior_red_[1]=0;
    setup(s,"r5k1/8/8/8/8/8/8/R5K1 w - - 0 1");
    auto ckeys=s.correction_keys();
    s.update_correction(0,64,2,ckeys,s.correction_sample_weight(BOUND_EXACT,2,0));
    check(s.corr_pawn_[WHITE][ckeys.pawn]==0,"zero-weight sample does not train");
    s.update_correction(0,64,7,ckeys,s.correction_sample_weight(BOUND_LOWER,7,0));
    check(s.corr_pawn_[WHITE][ckeys.pawn]==256,"actual bound sample half weight");
    setup(s,"r5k1/8/8/8/8/8/8/R5K1 w - - 0 1");
    ckeys=s.correction_keys();
    s.update_correction(0,64,7,ckeys,s.correction_sample_weight(BOUND_EXACT,7,0));
    check(s.corr_pawn_[WHITE][ckeys.pawn]==512,"actual exact sample full weight");
    s.params.corr_reliable=0;
    // Continuation horizon and null-context barrier.
    s.params.cont_hist=s.params.cont4=1; s.params.cont_skip_null=0;
    setup(s, Position::START_FEN);
    for (int j=1;j<=4;++j) {s.stack_piece_[j]=j; s.stack_to_[j]=j*3;}
    const int piece=make_piece(WHITE,ROOK), to=32;
    s.update_cont(4,piece,to,1000);
    check(s.cont_score(4,piece,to)==3000,"four-ply context adds third table");
    s.params.cont4=0;
    check(s.cont_score(4,piece,to)==2000,"two-ply mode ignores third table");
    s.params.cont4=1;
    s.stack_piece_[3]=NO_PIECE;
    check(s.cont_score(4,piece,to)==2000,"legacy crosses null context");
    s.params.cont_skip_null=1;
    check(s.cont_score(4,piece,to)==1000,"null barrier truncates context");
    s.update_cont(4,piece,to,500);
    s.params.cont_skip_null=0;
    check(s.cont_score(4,piece,to)==2470,"third table not updated across null");
    // Countermove actual quiet beta cutoff, plus ordering readback.
    s.params.counter_move=1;
    s.params.corr_hist=0;
    s.params.diag_no_nmp=1; s.params.rfp_max_depth=0;
    setup(s,"6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1");
    const auto mate=parse_uci_move(s.pos_,"d1d8");
    check(mate!=Move(),"mate fixture");
    s.stack_piece_[1]=make_piece(BLACK,PAWN); s.stack_to_[1]=44;
    s.tt.store(s.pos_.key(),0,mate,0,0,BOUND_UPPER);
    check(s.negamax(1,-1,0,1)>=VALUE_MATE_BOUND,"quiet mate cutoff");
    check(s.counters_[make_piece(BLACK,PAWN)][44]==mate,"countermove learned");
    s.killers_[1][0]=s.killers_[1][1]=Move();
    MoveList l; l.add(mate); int score[256]{};
    s.score_moves(l,score,1,Move());
    check(score[0]==1<<20,"countermove priority");
    s.clear();
    check(s.counters_[make_piece(BLACK,PAWN)][44]==Move(),"newgame resets counters");
    // Double extensions have hard path, PV and margin limits.
    check(s.singular_extension(-100,0,10,5,false)==1,"legacy single extension");
    s.params.singular_double=1;
    check(s.singular_extension(-100,0,10,5,false)==2,"strong non-PV singularity");
    check(s.singular_extension(-5,0,10,5,false)==1,"borderline singularity stays one");
    check(s.singular_extension(0,0,10,5,false)==0,"no singularity");
    check(s.singular_extension(-100,0,10,5,true)==1,"PV stays one");
    s.double_extensions_=2;
    check(s.singular_extension(-100,0,10,5,false)==1,"path budget");
    s.double_extensions_=0;
    check(s.singular_extension(-100,0,10,MAX_PLY/2,false)==1,"late-ply budget");
    // End-to-end combined smoke: not a release recipe, only interaction coverage.
    auto combined=std::make_unique<Search>(4);
    auto& q=combined->params;
    q.corr_hist=q.corr_minor=q.corr_major=q.corr_cont2=q.corr_keys_v2=q.corr_bound_safe=q.corr_qsearch=1;
    q.corr_limit=127; q.corr_reliable=1;
    q.cont_hist=q.cont4=q.cont_skip_null=q.counter_move=1;
    q.singular=q.singular_double=q.singular_pv_safe=q.post_lmr=q.lmr_frac=1;
    q.threat_live_cutoff=q.threat_ordering=q.threat_lmr=q.threat_futility=1;
    q.threat_safe_escape=q.threat_defender_see=q.threat_severity_lmr=q.threat_see=1;
    combined->apply_params();
    Position board;
    check(board.set_fen("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"),"combined fixture");
    Limits lim; lim.depth=9;
    const auto result=combined->run(board,{},lim);
    check(result.depth==9 && parse_uci_move(board,result.best.str())==result.best,"combined legal result");
    check(combined->double_extensions_==0 && combined->pos_.key()==board.key(),"extension budget and board restored");
    std::cout<<checks<<" N6 search checks passed\n";
    return 0;
  } catch(const std::exception& e) {
    std::cerr<<"FAIL check "<<checks<<": "<<e.what()<<'\n';
    return 1;
  }
}
