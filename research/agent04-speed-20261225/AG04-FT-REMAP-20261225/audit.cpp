#include "nnue.hpp"
#include "position.hpp"
#include "movegen.hpp"
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <random>
#include <string>
#include <vector>
using namespace bt;
constexpr int NF=6144, H=32;
using Row=std::array<uint16_t,H>;
using Mask=std::array<bool,NF>;
struct Layout {
 std::array<int,NF> id{};
 std::vector<int> inverse;
 std::vector<Row> rows;
 explicit Layout(const Mask& m,const std::vector<Row>& full) {
  id.fill(-1);
  for(int i=0;i<NF;i++) if(m[i]) { id[i]=int(rows.size());inverse.push_back(i); rows.push_back(full[i]); }
  for(int i=0;i<NF;i++) if(m[i]) {assert(inverse[id[i]]==i);assert(rows[id[i]]==full[i]);}
 }
};
bool near(int a,int b){return std::max(std::abs(a/8-b/8),std::abs(a%8-b%8))<=1;}
std::string fen(const std::array<char,64>& b,int stm){std::string s;for(int r=7;r>=0;r--){int n=0;for(int f=0;f<8;f++){char c=b[r*8+f];if(!c){n++;continue;}if(n){s+=char('0'+n); n=0;}s+=c;}if(n)s+=char('0'+n);if(r)s+='/';}return s+(stm?" b - - 0 1":" w - - 0 1");}
bool rank_pawn(int sq){return sq/8==0 || sq/8==7;}
Mask enumerate(bool mirror,bool strict){
 Mask m{};
 for(int p=0;p<2;p++)for(int k=0;k<64;k++){
  auto ks=nnue::king_state(p,k,mirror);
  for(int pc=0;pc<12;pc++)for(int sq=0;sq<64;sq++){
   int rel=color_of(pc)!=p,pt=type_of(pc);
   if(pt==KING&&rel==0&&sq!=k)continue;
   if(pt==KING&&rel==1&&near(k,sq))continue;
   if(sq==k&&!(pt==KING&&rel==0))continue;
   if(strict&&pt==PAWN&&rank_pawn(sq))continue;
   int i=nnue::feature_index_kb(p,pc,sq,ks);assert(i>=0&&i<NF);m[i]=true;
  }
 }
 return m;
}
Mask geometry(bool mir,bool strict){
 Mask m{};
 for(int b=0;b<8;b++)for(int rel=0;rel<2;rel++)for(int pt=0;pt<6;pt++)for(int sq=0;sq<64;sq++){
  bool own_in=false,away=false;
  for(int r=b/2*2;r<b/2*2+2;r++)for(int f=(b%2)*(mir?2:4);f<(b%2+1)*(mir?2:4);f++){
   int k=r*8+f;own_in|=k==sq;away|=!near(k,sq);
  }
  bool ok=pt!=KING || (rel?away:own_in);
  if(strict&&pt==PAWN&&rank_pawn(sq))ok=false;
  m[b*768+rel*384+pt*64+sq]=ok;
 }
 return m;
}
using Acc=std::array<uint16_t,H>;
Acc apply(Acc a,const Row& row,int sign){for(int h=0;h<H;h++)a[h]=uint16_t(int(a[h])+sign*int(row[h]));return a;}
std::vector<int> features(const Position& p,int side,bool mir){int f[64];int n=nnue::active_features(p,side,f,true,mir);std::vector<int> v(f,f+n);std::sort(v.begin(),v.end());return v;}
Acc calc(const std::vector<Row>& full,const Layout& l,const std::vector<int>& f){
 Acc a{},b{}; for(int i:f){assert(l.id[i]>=0);a=apply(a,full[i],1);b=apply(b,l.rows[l.id[i]],1);}assert(a==b);return a;
}
void delta(const std::vector<Row>& full,const Layout& l,const std::vector<int>& before,const std::vector<int>& after){
 Acc a=calc(full,l,before); std::vector<int> sub,add;
 std::set_difference(before.begin(),before.end(),after.begin(),after.end(),std::back_inserter(sub));
 std::set_difference(after.begin(),after.end(),before.begin(),before.end(),std::back_inserter(add));
 for(int i:sub)a=apply(a,l.rows[l.id[i]],-1);for(int i:add)a=apply(a,l.rows[l.id[i]],1);assert(a==calc(full,l,after));
}
int main(){
 std::vector<Row> full(NF); std::mt19937 rng(20261225);for(auto& r:full)for(auto& x:r)x=uint16_t(rng());
 for(bool mir:{false,true}){
  auto strict=enumerate(mir,true),parser=enumerate(mir,false);
  assert(strict==geometry(mir,true));assert(parser==geometry(mir,false));
  Layout ls(strict,full),lp(parser,full);
  size_t pairs=0, edge_witness=0, boards=0,moves=0,castle=0,ep=0,promo=0,nulls=0,slot_same=0,slot_changed=0,finny_reuse=0;
  // Every king square and every legal separation. Check actual production FEN parser.
  for(int k=0;k<64;k++)for(int o=0;o<64;o++)if(k!=o){
    std::array<char,64>b{};b[k]='K';b[o]='k';Position p;
    bool ok=p.set_fen(fen(b,0));assert(ok==!near(k,o));
    if(ok){pairs++;for(int s=0;s<2;s++)calc(full,ls,features(p,s,mir));}
  }
  // Parser accepts at least some board-edge pawn placements; transparent strict omission is unsafe.
  for(int p=0;p<2;p++)for(int sq=0;sq<64;sq++)if(rank_pawn(sq)){
   std::array<char,64>b{};b[27]='K';b[63-9]='k';b[sq]=p?'p':'P';
   Position x;if(x.set_fen(fen(b,p))){
    edge_witness++;for(int s=0;s<2;s++){auto fs=features(x,s,mir);calc(full,lp,fs);assert(std::any_of(fs.begin(),fs.end(),[&](int i){return ls.id[i]<0;}));}
   }
  }
  const char* seedfens[]={Position::START_FEN,"r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1","r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1","4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1","4k3/8/8/8/3Pp3/8/8/4K3 b - d3 0 1","1r2k3/P7/8/8/8/8/7p/4K1R1 w - - 0 1","1r2k3/P7/8/8/8/8/7p/4K1R1 b - - 0 1"};
  // Simulate each perspective's Finny cache keyed by bucket+mirror, then child incremental deltas.
  std::array<std::array<std::vector<int>,16>,2> cache;
  for(const char* root:seedfens)for(int trial=0;trial<8;trial++){
   Position p;assert(p.set_fen(root));
   for(int ply=0;ply<48;ply++){
    ++boards;std::array<std::vector<int>,2> current;
    for(int s=0;s<2;s++){
      current[s]=features(p,s,mir);
      auto ks=nnue::king_state(s,p.king_sq(Color(s)),mir);
      auto& c=cache[s][ks.slot()];if(!c.empty()){delta(full,ls,c,current[s]);finny_reuse++;}else calc(full,ls,current[s]);c=current[s];
    }
    if(!p.in_check()){Undo nu;p.make_null(nu);for(int s=0;s<2;s++)assert(features(p,s,mir)==current[s]);p.unmake_null(nu);nulls++;}
    MoveList ml;generate_legal(p,ml);if(!ml.n)break;
    for(auto m:ml){Undo u;p.make(m,u);moves++;castle+=m.flags()==KING_CASTLE||m.flags()==QUEEN_CASTLE;ep+=m.flags()==EP_CAPTURE;promo+=m.is_promo();
      for(int s=0;s<2;s++){auto aft=features(p,s,mir);auto newks=nnue::king_state(s,p.king_sq(Color(s)),mir);
        p.unmake(m,u);auto oldks=nnue::king_state(s,p.king_sq(Color(s)),mir);p.make(m,u);
        if(newks.slot()==oldks.slot()){delta(full,ls,current[s],aft);slot_same++;}
        else{calc(full,ls,aft);slot_changed++;}
      }
      p.unmake(m,u);
    }
    Undo u;p.make(ml.m[rng()%ml.n],u);
   }
  }
  assert(castle&&ep&&promo&&slot_changed&&slot_same&&nulls&&edge_witness);
  std::cout<<(mir?"A3":"A2")<<" strict_rows="<<ls.rows.size()<<" parser_rows="<<lp.rows.size()<<" legal_king_pairs="<<pairs<<" edge_pawn_witness="<<edge_witness
  <<" boards="<<boards<<" legal_moves="<<moves<<" castling="<<castle<<" ep="<<ep<<" promotions="<<promo<<" null="<<nulls<<" same_slot="<<slot_same<<" changed_slot="<<slot_changed<<" finny_reuse="<<finny_reuse<<" parity=PASS\n";
 }
}
