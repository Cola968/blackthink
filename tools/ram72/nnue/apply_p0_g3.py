#!/usr/bin/env python3
"""Materialize isolated P0 patch only onto exact G3-E04 source copy.
Never run on canonical production tree. No compilation/launch/training implicit.
"""
import argparse, hashlib, pathlib

PINS = {
 'nnue.hpp':'e167e4f209ea8e0a6f6adbcdd052819e070e42e21764f049f9cb45ad63b40bbe',
 'nnue.cpp':'248fe06a613c8ac44ef95adf3da75c2e7ee45f10b52bde445a368aa518d56a28',
 'evaluator.hpp':'56358d1bc0cddc019db784674208e7714716a95adbcab37455f4a052eb942ca4',
 'evaluator.cpp':'15a16b15e25f07734dba8ee9a33d22283ae247c84fee86273caa76c6893e432f',
}
def one(s,a,b):
    if s.count(a)!=1: raise RuntimeError(f"anchor count {s.count(a)}: {a[:80]}")
    return s.replace(a,b)
def patch(root):
    root=root.resolve()
    if not root.name.startswith('p0-isolated-'): raise ValueError('copy basename must begin p0-isolated-')
    paths={k:root/'src'/k for k in PINS}
    for k,p in paths.items():
        if hashlib.sha256(p.read_bytes()).hexdigest()!=PINS[k]: raise ValueError(f'not exact source: {k}')
    h,n,e,c=(paths[k].read_text() for k in PINS)
    # Memory delta exactly 48*H bytes.
    h=one(h,'constexpr std::size_t MAX_FILE_BYTES = HEADER_BYTES + payload_bytes(MAX_HIDDEN, NUM_FEATURES_KB);',
          'constexpr int P0_ROWS=48, P0_MAX_ACTIVE=64;\nconstexpr std::size_t MAX_FILE_BYTES = HEADER_BYTES + payload_bytes(MAX_HIDDEN, NUM_FEATURES_KB) + std::size_t(P0_ROWS)*MAX_HIDDEN;')
    h=one(h,'struct Network {','struct Network {\n  AlignedPtr<std::int8_t> p0; // BTP0 only, own pawn structure rows')
    h=one(h,'struct FeatureDelta {','int p0_features(U64 white, U64 black, int persp, int* out);\n\nstruct FeatureDelta {')
    n=one(n,'// ------------------------------------------------------------------ file format',
'''// P0: file/rank symmetry and exact two-bitboard dependency. No occupied-square or king input.
int p0_features(U64 white, U64 black, int persp, int* out) {
  constexpr U64 FILE_A=0x0101010101010101ULL;
  // Defensive for impossible pawn layouts accepted by legacy FEN parser; no out-of-range feature.
  if (__builtin_popcountll(white|black)>16 || ((white|black)&0xff000000000000ffULL)) return 0;
  U64 pawns[2]={white,black}; int n=0;
  for(int color=0;color<2;++color) {
    U64 own=pawns[color], enemy=pawns[color^1], todo=own;
    while(todo) {
      int sq=__builtin_ctzll(todo); todo&=todo-1;
      int f=sq&7,r=sq>>3,rr= color==WHITE?r:7-r;
      U64 file=FILE_A<<f, adj=(f?FILE_A<<(f-1):0) | (f<7?FILE_A<<(f+1):0);
      U64 ahead=color==WHITE? (~U64(0)<<(8*(r+1))):((U64(1)<<(8*r))-1);
      U64 conn=(U64(255)<<(8*r)) | (U64(255)<<(8*(color==WHITE?r-1:r+1)));
      bool flag[4]={!(enemy&(file|adj)&ahead), !(own&adj), __builtin_popcountll(own&file)>=2, bool(own&adj&conn)};
      for(int k=0;k<4;++k) if(flag[k]) out[n++]=(color!=persp)*24+k*6+rr-1;
    }
  }
  return n;
}

// ------------------------------------------------------------------ file format''')
    n=one(n,'constexpr std::size_t HEAD = 48;','constexpr std::size_t HEAD = 48;\n  const bool p0 = size >= HEAD && std::memcmp(data,"BTP0",4)==0;')
    n=one(n,'* 2 + n1 + floats * 4)', '* 2 + (p0?std::size_t(P0_ROWS)*H:0) + n1 + floats * 4)')
    n=one(n,'take(net->l0b, std::size_t(H));','take(net->l0b, std::size_t(H));\n  if(p0) take(net->p0, std::size_t(P0_ROWS)*H);')
    n=one(n,'  for (std::size_t i = 0; i < std::size_t(H); ++i)\n    if (std::abs(int(net->l0b[i])) + ACC_BOUND_TERMS * max_abs[i] > 32767) return fail("accumulator overflow bound violated");',
'''  for (std::size_t i = 0; i < std::size_t(H); ++i) {
    int extra=0;
    if(p0) for(int row=0; row<P0_ROWS; ++row) {
      int q=int(net->p0[std::size_t(row)*H+i]);
      if(q == -128) return fail("P0 weights must be in [-127,127]");
      extra=std::max(extra,std::abs(q));
    }
    if(std::abs(int(net->l0b[i])) + ACC_BOUND_TERMS * max_abs[i] + P0_MAX_ACTIVE*extra > 32767)
      return fail("accumulator overflow bound violated");
  }''')
    n=one(n,'std::memcmp(data, "BTN4", 4) == 0) return load_deep', '(std::memcmp(data, "BTN4", 4) == 0 || std::memcmp(data, "BTP0", 4) == 0)) return load_deep')
    e=one(e,'  struct Change {','''  // P0 sums stored outside Finny/lazy piece accumulator.
  static constexpr int P0_CACHE=16;
  nnue::AlignedPtr<std::int16_t> pawn_acc_;
  U64 pawn_keys_[P0_CACHE][2]{};
  bool pawn_valid_[P0_CACHE]{};
  const std::int16_t* pawn_sums(const Position& pos);
  struct Change {''')
    c=one(c,'  top_ = 0;\n  if (net_) {','  top_ = 0;\n  std::memset(pawn_valid_,0,sizeof(pawn_valid_));\n  pawn_acc_.reset();\n  if (net_) {\n    if(net_->p0) pawn_acc_=nnue::aligned_array<std::int16_t>(std::size_t(P0_CACHE)*2*net_->hidden);')
    c=one(c,'int Evaluator::evaluate(const Position& pos) {',
'''const std::int16_t* Evaluator::pawn_sums(const Position& pos) {
  const U64 wp=pos.pieces(WHITE,PAWN), bp=pos.pieces(BLACK,PAWN);
  const U64 mixed=(wp*0x9e3779b97f4a7c15ULL) ^ std::rotl(bp*0xc2b2ae3d27d4eb4fULL,23);
  const int slot=int((mixed^(mixed>>32))&(P0_CACHE-1));
  auto* dst=pawn_acc_.get()+std::size_t(slot)*2*hidden_;
  if(!pawn_valid_[slot]||pawn_keys_[slot][0]!=wp||pawn_keys_[slot][1]!=bp) {
    for(int p=0;p<2;++p) {
      int ids[nnue::P0_MAX_ACTIVE]; int n=nnue::p0_features(wp,bp,p,ids);
      auto* out=dst+p*hidden_;
      std::memset(out,0,std::size_t(hidden_)*sizeof(*out));
      for(int k=0;k<n;++k) {
        const auto* row=net_->p0.get()+std::size_t(ids[k])*hidden_;
        for(int i=0;i<hidden_;++i) out[i]=std::int16_t(int(out[i])+int(row[i]));
      }
    }
    pawn_keys_[slot][0]=wp; pawn_keys_[slot][1]=bp; pawn_valid_[slot]=true;
  }
  return dst;
}
int Evaluator::evaluate(const Position& pos) {''')
    c=one(c,'  const int v = nnue::evaluate(*net_, acc_ptr(top_, stm), acc_ptr(top_, stm ^ 1), nnue::output_bucket(pos, net_->bucket_scheme));',
'''  int v;
  if(net_->p0) {
    alignas(64) std::int16_t sum[2][nnue::MAX_HIDDEN];
    const auto* pawns=pawn_sums(pos);
    for(int p=0;p<2;++p) {
      const auto* a=acc_ptr(top_,p); const auto* b=pawns+p*hidden_;
      for(int i=0;i<hidden_;++i) sum[p][i]=std::int16_t(int(a[i])+int(b[i]));
      if(g_verify.load(std::memory_order_relaxed)) {
        int ids[nnue::P0_MAX_ACTIVE], f[64];
        int n=nnue::p0_features(pos.pieces(WHITE,PAWN),pos.pieces(BLACK,PAWN),p,ids);
        int nf=nnue::active_features(pos,p,f,net_->king_buckets(),net_->mirrored);
        for(int i=0;i<hidden_;++i) {
          int val=net_->l0b[i];
          for(int k=0;k<nf;++k) val+=int(net_->l0w[std::size_t(f[k])*hidden_+i]);
          for(int k=0;k<n;++k) val+=int(net_->p0[std::size_t(ids[k])*hidden_+i]);
          if(val!=int(sum[p][i])) { ++g_mismatches; break; }
        }
      }
    }
    v=nnue::evaluate(*net_,sum[stm],sum[stm^1],nnue::output_bucket(pos,net_->bucket_scheme));
  } else v=nnue::evaluate(*net_, acc_ptr(top_, stm), acc_ptr(top_, stm ^ 1), nnue::output_bucket(pos, net_->bucket_scheme));''')
    for k,s in zip(PINS,(h,n,e,c)):
        paths[k].write_text(s)
        print(k, hashlib.sha256(paths[k].read_bytes()).hexdigest())
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('isolated_copy',type=pathlib.Path);patch(a.parse_args().isolated_copy)
