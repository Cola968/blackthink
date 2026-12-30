#pragma once
#include <algorithm>
#include <vector>
#include "movegen.hpp"
namespace bt::claim {
struct Status { bool automatic=false, available=false, mate=false; };
// keys includes current position. Only reversible legal-history suffix is eligible.
// Position's existing G3 key uses legal EP availability and exact castling rights.
inline int occurrences(const Position& p,const std::vector<U64>& keys) {
  int n=1, lim=std::min(p.halfmove,int(keys.size())-1);
  for(int i=2;i<=lim;i+=2) if(keys[keys.size()-1-i]==p.key()) ++n;
  return n;
}
inline Status status_known(const Position& p,const std::vector<U64>& keys,int reps,bool opponent_repeat,Move excluded=Move(),int policy=1) {
  const bool server=policy==2;
  const bool automatic=server ? (p.halfmove>=100 || reps>=3) : (p.halfmove>=150 || reps>=5);
  const bool current=!server && (p.halfmove>=100 || reps>=3);
  const bool prospective=!server && (p.halfmove>=99 || opponent_repeat);
  if(!automatic && !current && !prospective) return {};
  Position legalpos=p; MoveList legal;generate_legal(legalpos,legal);
  if(!legal.n) return {!p.in_check(),false,p.in_check()};
  if(automatic) return {true,false,false};
  if(current) return {false,true,false};
  for(Move m:legal) {
    if(m==excluded) continue;
    Position child=p;Undo u;child.make(m,u);
    if(child.halfmove>=100) return {false,true,false};
    // Capture/pawn move resets clock, so cannot repeat an earlier position.
    if(!child.halfmove) continue;
    int count=1, childlim=std::min(child.halfmove-1,int(keys.size())-1);
    for(int i=1;i<=childlim;i+=2) if(keys[keys.size()-1-i]==child.key() && ++count>=3)
      return {false,true,false};
  }
  return {};
}
inline U64 avalanche(U64 x) {
  x^=x>>30;x*=0xbf58476d1ce4e5b9ULL;x^=x>>27;x*=0x94d049bb133111ebULL;return x^(x>>31);
}
inline constexpr U64 seed=0x5d1b834aff7316ddULL;
inline U64 append(U64 h,U64 key){return avalanche(h ^ key ^ 0x9e3779b97f4a7c15ULL);}
struct Entry {
  U64 digest=seed;
  int count=0,reps=0;
  bool repeated[2]={false,false};
};
inline Entry recompute(const Position& p,const std::vector<U64>& keys){
  Entry e;
  const int lim=std::min(p.halfmove,int(keys.size())-1);
  e.count=lim+1;
  e.reps=occurrences(p,keys);
  for(int i=lim;i>=0;--i){
    const U64 k=keys[keys.size()-1-i];e.digest=append(e.digest,k);
    const Color c=(i&1)?~p.side:p.side;
    if(!e.repeated[c])for(int j=i+2;j<=lim;j+=2)if(k==keys[keys.size()-1-j]){e.repeated[c]=true;break;}
  }
  return e;
}
inline U64 context_key(const Position& p,const Entry& e,bool root,int null_depth,int policy=1){
  return avalanche(e.digest ^ avalanche(U64(p.halfmove) ^ (U64(root)<<32) ^ (U64(null_depth)<<40) ^ (U64(e.count)<<48) ^ avalanche(U64(policy)) ^ seed) ^ p.key());
}
inline Status status(const Position& p,const std::vector<U64>& keys,Move excluded=Move(),int policy=1){
  const Entry e=recompute(p,keys);
  return status_known(p,keys,e.reps,e.repeated[~p.side],excluded,policy);
}
inline U64 tt_key(const Position& p,const std::vector<U64>& keys,bool root,int null_depth,int policy=1){
  return context_key(p,recompute(p,keys),root,null_depth,policy);
}
// Push/pop mirrors real and fictitious make/unmake; irreversible move resets context.
// O(1) rolling digest, O(reversible suffix) current key count, no repeated full hashing.
class History {
  std::vector<Entry> stack_;
 public:
  void reset(const Position& p,const std::vector<U64>& keys){
    stack_.clear();stack_.reserve(160);stack_.push_back(recompute(p,keys));
  }
  void push(const Position& p,const std::vector<U64>& keys){
    Entry e=p.halfmove ? stack_.back() : Entry{};
    e.digest=append(e.digest,p.key());++e.count;
    e.reps=occurrences(p,keys);
    if(e.reps>=2)e.repeated[p.side]=true;
    stack_.push_back(e);
  }
  void pop(){stack_.pop_back();}
  const Entry& current()const{return stack_.back();}
  Status status(const Position& p,const std::vector<U64>& keys,Move excluded=Move(),int policy=1)const{
    const Entry& e=current();return status_known(p,keys,e.reps,e.repeated[~p.side],excluded,policy);
  }
  U64 key(const Position& p,bool root,int null_depth,int policy=1)const{return context_key(p,current(),root,null_depth,policy);}
};
}
