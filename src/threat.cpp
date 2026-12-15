// Original geometric attack features and bounded integer residual head.
// These are geometric attacks, not legal capture/recapture or SEE assertions.
#include "threat.hpp"
#include <algorithm>
#include <bit>
#include <fstream>
#include <sstream>
namespace bt::threat {
namespace {
constexpr U64 A=0x0101010101010101ULL,H=A<<7;
template<int D> U64 step(U64 b){
 if constexpr(D==1) return (b&~H)<<1;
 if constexpr(D==-1) return (b&~A)>>1;
 if constexpr(D==8) return b<<8;
 if constexpr(D==-8) return b>>8;
 if constexpr(D==9) return (b&~H)<<9;
 if constexpr(D==7) return (b&~A)<<7;
 if constexpr(D==-9) return (b&~A)>>9;
 if constexpr(D==-7) return (b&~H)>>7;
}
template<int D> U64 ray(U64 b,U64 empty){
 // Parallel propagation through 1, 2 and 4 empty squares. Last step includes first blocker.
 U64 g=b,p=empty;
 g|=p&step<D>(g); p&=step<D>(p);
 g|=p&step<D>(step<D>(g)); p&=step<D>(step<D>(p));
 g|=p&step<D>(step<D>(step<D>(step<D>(g))));
 return step<D>(g);
}
U64 neighbors(U64 b){return step<1>(b)|step<-1>(b)|step<8>(b)|step<-8>(b)|step<9>(b)|step<7>(b)|step<-9>(b)|step<-7>(b);}
U64 knight(U64 b){
 U64 left=step<-1>(b),right=step<1>(b);
 return ((left|right)<<16)|((left|right)>>16)|
        ((step<-1>(left)|step<1>(right))<<8)|((step<-1>(left)|step<1>(right))>>8);
}
U64 diag(U64 b,U64 e){return ray<9>(b,e)|ray<7>(b,e)|ray<-9>(b,e)|ray<-7>(b,e);}
U64 orth(U64 b,U64 e){return ray<1>(b,e)|ray<-1>(b,e)|ray<8>(b,e)|ray<-8>(b,e);}
U64 calc(int pc,U64 b,U64 empty){
 if(!b)return 0;
 switch(type_of(pc)){
 case PAWN:return color_of(pc)==WHITE?step<9>(b)|step<7>(b):step<-9>(b)|step<-7>(b);
 case KNIGHT:return knight(b);
 case BISHOP:return diag(b,empty);
 case ROOK:return orth(b,empty);
 case QUEEN:return diag(b,empty)|orth(b,empty);
 case KING:return neighbors(b);
 default:return 0;
 }
}
}
void refresh(const Position& p,State& s,const State* parent){
 // Lazy delta refresh: reuse unchanged leaper maps and slider maps whose previously
 // reached squares (including blockers) did not change occupancy. This is safe even
 // when a move changes type/side on an already occupied square: piece bitboards
 // are compared independently. Unavailable parent -> full refresh.
 const auto occ=p.occupied(); const U64 delta=parent&&parent->valid?occ^parent->occupied:~U64(0);
 s.occupied=occ;
 for(int pc=0;pc<12;++pc){
   U64 b=p.pieces(color_of(pc),type_of(pc));s.pieces[pc]=b;
   auto t=type_of(pc);bool slider=t==BISHOP||t==ROOK||t==QUEEN;
   s.attacks[pc]=(parent&&parent->valid&&b==parent->pieces[pc]&&
                 (!slider||!(delta&parent->attacks[pc])))?parent->attacks[pc]:calc(pc,b,~occ);
 }
 U64 all[2]={};
 for(int c=0;c<2;++c)for(int t=0;t<6;++t)all[c]|=s.attacks[c*6+t];
 for(int c=0;c<2;++c){
  int o=c*PER_SIDE,enemy=(c^1)*6;
  U64 cheaper[5]={0,s.attacks[enemy+PAWN],s.attacks[enemy+PAWN],s.attacks[enemy+PAWN]|s.attacks[enemy+KNIGHT]|s.attacks[enemy+BISHOP],s.attacks[enemy+PAWN]|s.attacks[enemy+KNIGHT]|s.attacks[enemy+BISHOP]|s.attacks[enemy+ROOK]};
  for(int t=0;t<5;++t){
   U64 targets=s.pieces[c*6+t]&all[c^1];
   s.features[o+t]=std::popcount(targets);
   s.features[o+5+t]=std::popcount(targets&~all[c]);
   s.features[o+10+t]=std::popcount(s.pieces[c*6+t]&cheaper[t]);
  }
  s.features[o+15]=std::popcount(neighbors(s.pieces[c*6+KING])&all[c^1]);
 }
 s.valid=true;
}
Features oriented(const State& s,Color c){Features f;for(int i=0;i<INPUTS;++i)f[i]=s.features[(i+int(c)*PER_SIDE)%INPUTS];return f;}
int probe_score(const Features& f){
 // Predeclared small penalties, not fitted to positions. Diagnostic only.
 constexpr int hanging[5]={3,10,10,16,24},cheap[5]={0,4,4,7,10};
 int penalty[2]={};
 for(int c=0;c<2;++c){int o=c*PER_SIDE;
  for(int t=0;t<5;++t)penalty[c]+=2*f[o+t]+hanging[t]*f[o+5+t]+cheap[t]*f[o+10+t];
  penalty[c]+=3*f[o+15];
 }
 return std::clamp(penalty[1]-penalty[0],-SCORE_CAP,SCORE_CAP);
}
int Model::infer(const Features& f)const{
 // Weights and bias in 1/8 units; clipped ReLU hidden outputs in [0,127]
 // (0..15.875 real), output weights also in 1/8 units; accumulator scaled by 64.
 int v=output_bias;
 for(int j=0;j<HIDDEN;++j){int z=bias[j];for(int i=0;i<INPUTS;++i)z+=weights[j][i]*f[i];v+=output[j]*std::clamp(z,0,127);}
 return std::clamp(v/64,-SCORE_CAP,SCORE_CAP); // truncate towards zero, same as exporter
}
std::string checksum_hex(const std::array<std::uint8_t,32>& bytes){constexpr char digits[]="0123456789abcdef";std::string s;for(auto b:bytes){s+=digits[b>>4];s+=digits[b&15];}return s;}
std::shared_ptr<const Model> load(const std::string& path,const std::array<std::uint8_t,32>& base,std::string& error){
 std::ifstream in(path,std::ios::binary|std::ios::ate);if(!in||in.tellg()<0||in.tellg()>8192){error="unreadable or oversized model";return {};}
 in.seekg(0);std::string tag,hash;int n,h;
 if(!(in>>tag>>hash>>n>>h)||tag!="BTTHREAT1"||hash!=checksum_hex(base)||n!=INPUTS||h!=HIDDEN){error="format or base NNUE checksum mismatch";return {};}
 auto m=std::make_shared<Model>();m->base_checksum=base;
 auto read=[&](int& x,int limit){return bool(in>>x)&&x>=-limit&&x<=limit;};
 for(int j=0;j<HIDDEN;++j){if(!read(m->bias[j],1024)||!read(m->output[j],4096)){error="invalid hidden/output coefficient";return {};}
  for(int& w:m->weights[j])if(!read(w,1024)){error="invalid input coefficient";return {};}}
 if(!read(m->output_bias,6144)||in>>tag){error="invalid output bias or trailing fields";return {};}
 return m;
}
}
