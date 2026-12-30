#!/usr/bin/env python3
"""Materialize independent P0Lite L1 injection onto frozen G3 source copy only."""
import argparse,pathlib,hashlib
PINS={
 'nnue.hpp':'e167e4f209ea8e0a6f6adbcdd052819e070e42e21764f049f9cb45ad63b40bbe',
 'nnue.cpp':'248fe06a613c8ac44ef95adf3da75c2e7ee45f10b52bde445a368aa518d56a28',
 'evaluator.hpp':'56358d1bc0cddc019db784674208e7714716a95adbcab37455f4a052eb942ca4',
 'evaluator.cpp':'15a16b15e25f07734dba8ee9a33d22283ae247c84fee86273caa76c6893e432f'}
def one(s,a,b):
    if s.count(a)!=1:raise RuntimeError('anchor count '+str(s.count(a))+': '+a[:80])
    return s.replace(a,b)
def patch(root):
    root=root.resolve()
    if not root.name.startswith('p0lite-isolated-'):raise ValueError('copy basename must begin p0lite-isolated-')
    paths={k:root/'src'/k for k in PINS}
    for k,p in paths.items():
        if hashlib.sha256(p.read_bytes()).hexdigest()!=PINS[k]:raise ValueError('wrong source '+k)
    h,n,e,c=(paths[k].read_text() for k in PINS)
    h=one(h,'constexpr std::size_t MAX_FILE_BYTES = HEADER_BYTES + payload_bytes(MAX_HIDDEN, NUM_FEATURES_KB);',
'''constexpr int PL_ROWS=84,PL_ACTIVE=10,PL_SCALE=127*64,PL_L1=16;
constexpr std::size_t PL_BYTES=std::size_t(BUCKETS)*PL_ROWS*PL_L1*2;
constexpr std::size_t MAX_FILE_BYTES = HEADER_BYTES + payload_bytes(MAX_HIDDEN, NUM_FEATURES_KB)+PL_BYTES;
static_assert(std::int64_t(MAX_HIDDEN)*127*128+PL_ACTIVE*PL_SCALE<2147483647LL);''')
    h=one(h,'struct Network {','struct Network {\n  AlignedPtr<std::int16_t> pl; // BTPL: 8x84x16, units 1/8128 of L1')
    h=one(h,'struct FeatureDelta {','int pl_features(U64 white,U64 black,int persp,int* ids);\n\nstruct FeatureDelta {')
    h=one(h,'int evaluate(const Network&, const std::int16_t* stm_acc, const std::int16_t* nstm_acc, int bucket);',
'''int evaluate(const Network&, const std::int16_t* stm_acc, const std::int16_t* nstm_acc, int bucket);
int evaluate_pl(const Network&, const std::int16_t* stm_acc, const std::int16_t* nstm_acc, int bucket,const std::int32_t* pl);''')
    n=one(n,'// ------------------------------------------------------------------ file format',
'''// P0Lite: per relative color counts + highest passer advancement.
int pl_features(U64 white,U64 black,int persp,int* ids) {
  constexpr U64 FILE_A=0x0101010101010101ULL;
  if(__builtin_popcountll(white)>8||__builtin_popcountll(black)>8||((white|black)&0xff000000000000ffULL)) return 0;
  U64 pawns[2]={white,black};int n=0;
  for(int rel=0;rel<2;++rel) {
    int color=persp^rel,passed=0,advance=0,isolated=0,doubled=0,connected=0;
    U64 own=pawns[color],enemy=pawns[color^1],todo=own;
    // doubled excess counts extra pawns (8 - number of occupied files at most 7).
    for(int f=0;f<8;++f) doubled+=std::max(0,__builtin_popcountll(own&(FILE_A<<f))-1);
    while(todo) {
      int sq=__builtin_ctzll(todo);todo&=todo-1;
      int f=sq&7,r=sq>>3,rr=color==WHITE?r:7-r;
      U64 file=FILE_A<<f,adj=(f?FILE_A<<(f-1):0)|(f<7?FILE_A<<(f+1):0);
      U64 ahead=color==WHITE? (~U64(0)<<(8*(r+1))):((U64(1)<<(8*r))-1);
      U64 conn=(U64(255)<<(8*r)) | (U64(255)<<(8*(color==WHITE?r-1:r+1)));
      if(!(enemy&(file|adj)&ahead)) { ++passed;advance=std::max(advance,rr); }
      isolated+=!(own&adj);connected+=bool(own&adj&conn);
    }
    const int base=rel*42;
    ids[n++]=base+passed;ids[n++]=base+9+advance;ids[n++]=base+16+isolated;
    ids[n++]=base+25+doubled;ids[n++]=base+33+connected;
  }
  return n;
}

// ------------------------------------------------------------------ file format''')
    n=one(n,'constexpr std::size_t HEAD = 48;','constexpr std::size_t HEAD = 48;\n  const bool pl=size>=HEAD && std::memcmp(data,"BTPL",4)==0;')
    n=one(n,'* 2 + n1 + floats * 4)', '* 2 + (pl?PL_BYTES:0) + n1 + floats * 4)')
    n=one(n,'take(net->l0b, std::size_t(H));','''take(net->l0b, std::size_t(H));
  if(pl) {
    take(net->pl, PL_BYTES/2);
    for(std::size_t k=0;k<PL_BYTES/2;++k)
      if(std::abs(int(net->pl[k]))>PL_SCALE)return fail("PL L1 weight exceeds bound");
  }''')
    n=one(n,'std::memcmp(data, "BTN4", 4) == 0) return load_deep','(std::memcmp(data, "BTN4", 4) == 0 || std::memcmp(data, "BTPL", 4)==0)) return load_deep')
    n=one(n,'__attribute__((target("avx2,fma,popcnt"))) static int evaluate_deep(const Network& net, const std::int16_t* stm, const std::int16_t* nstm, int bucket) {',
'''template<bool PL>
__attribute__((target("avx2,fma,popcnt"))) static int evaluate_deep(const Network& net, const std::int16_t* stm, const std::int16_t* nstm, int bucket,const std::int32_t* pl=nullptr) {''')
    n=one(n,'  const __m256 scale = _mm256_set1_ps(1.0f / (127.0f * 64.0f)), one = _mm256_set1_ps(1.0f), fz = _mm256_setzero_ps();',
'''  if constexpr(PL) {
    s0=_mm256_add_epi32(s0,_mm256_load_si256(reinterpret_cast<const __m256i*>(pl)));
    s1=_mm256_add_epi32(s1,_mm256_load_si256(reinterpret_cast<const __m256i*>(pl+8)));
  }
  const __m256 scale = _mm256_set1_ps(1.0f / (127.0f * 64.0f)), one = _mm256_set1_ps(1.0f), fz = _mm256_setzero_ps();''')
    n=one(n,'if (n.deep) return evaluate_deep(n, s, o, b);','if (n.deep) return evaluate_deep<false>(n, s, o, b);')
    n=one(n,'}  // namespace bt::nnue',
'''int evaluate_pl(const Network& n,const std::int16_t* s,const std::int16_t* o,int b,const std::int32_t* pl) {
  return evaluate_deep<true>(n,s,o,b,pl);
}
}  // namespace bt::nnue''')
    e=one(e,'  struct Change {',
'''  static constexpr int PL_CACHE=16;
  nnue::AlignedPtr<std::int32_t> pl_acc_;
  U64 pl_keys_[PL_CACHE][2]{};
  std::uint16_t pl_valid_[PL_CACHE]{};
  const std::int32_t* pl_sums(const Position& pos,int bucket,int stm);
  struct Change {''')
    c=one(c,'  top_ = 0;\n  if (net_) {','''  top_ = 0;
  std::memset(pl_valid_,0,sizeof(pl_valid_));pl_acc_.reset();
  if (net_) {
    if(net_->pl) pl_acc_=nnue::aligned_array<std::int32_t>(std::size_t(PL_CACHE)*2*nnue::BUCKETS*nnue::PL_L1);''')
    c=one(c,'int Evaluator::evaluate(const Position& pos) {',
'''const std::int32_t* Evaluator::pl_sums(const Position& pos,int bucket,int stm) {
  U64 wp=pos.pieces(WHITE,PAWN),bp=pos.pieces(BLACK,PAWN);
  U64 mixed=(wp*0x9e3779b97f4a7c15ULL)^std::rotl(bp*0xc2b2ae3d27d4eb4fULL,23);
  int slot=int((mixed^(mixed>>32))&(PL_CACHE-1)),entry=stm*nnue::BUCKETS+bucket;
  if(pl_keys_[slot][0]!=wp||pl_keys_[slot][1]!=bp) {
    pl_valid_[slot]=0;pl_keys_[slot][0]=wp;pl_keys_[slot][1]=bp;
  }
  auto* dst=pl_acc_.get()+(std::size_t(slot)*2*nnue::BUCKETS+entry)*nnue::PL_L1;
  if(!(pl_valid_[slot]&(1u<<entry))) {
    int ids[nnue::PL_ACTIVE],n=nnue::pl_features(wp,bp,stm,ids);
    for(int i=0;i<nnue::PL_L1;++i) dst[i]=0;
    for(int k=0;k<n;++k) {
      const auto* row=net_->pl.get()+(std::size_t(bucket)*nnue::PL_ROWS+ids[k])*nnue::PL_L1;
      for(int i=0;i<nnue::PL_L1;++i)dst[i]+=row[i];
    }
    pl_valid_[slot]|=std::uint16_t(1u<<entry);
  }
  return dst;
}
int Evaluator::evaluate(const Position& pos) {''')
    c=one(c,'  const int v = nnue::evaluate(*net_, acc_ptr(top_, stm), acc_ptr(top_, stm ^ 1), nnue::output_bucket(pos, net_->bucket_scheme));',
'''  const int bucket=nnue::output_bucket(pos,net_->bucket_scheme);
  int v;
  if(net_->pl) {
    const auto* pl=pl_sums(pos,bucket,stm);
    v=nnue::evaluate_pl(*net_,acc_ptr(top_,stm),acc_ptr(top_,stm^1),bucket,pl);
    if(g_verify.load(std::memory_order_relaxed)) {
      alignas(32) std::int32_t ref[nnue::PL_L1]{};
      int ids[nnue::PL_ACTIVE],n=nnue::pl_features(pos.pieces(WHITE,PAWN),pos.pieces(BLACK,PAWN),stm,ids);
      for(int i=0;i<nnue::PL_L1;++i)
        for(int k=0;k<n;++k) ref[i]+=int(net_->pl[(std::size_t(bucket)*nnue::PL_ROWS+ids[k])*nnue::PL_L1+i]);
      if(std::memcmp(ref,pl,sizeof(ref))!=0 || v!=nnue::evaluate_pl(*net_,acc_ptr(top_,stm),acc_ptr(top_,stm^1),bucket,ref)) ++g_mismatches;
    }
  } else v=nnue::evaluate(*net_,acc_ptr(top_,stm),acc_ptr(top_,stm^1),bucket);''')
    for k,s in zip(PINS,(h,n,e,c)):
        paths[k].write_text(s);print(k,hashlib.sha256(paths[k].read_bytes()).hexdigest())
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('isolated_copy',type=pathlib.Path);patch(a.parse_args().isolated_copy)
