#!/usr/bin/env python3
"""Materialize independent E0Lite L1 injection onto frozen G3 source copy only."""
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
    if not root.name.startswith('e0lite-isolated-'):raise ValueError('copy basename must begin e0lite-isolated-')
    paths={k:root/'src'/k for k in PINS}
    for k,p in paths.items():
        if hashlib.sha256(p.read_bytes()).hexdigest()!=PINS[k]:raise ValueError('wrong source '+k)
    h,n,e,c=(paths[k].read_text() for k in PINS)
    h=one(h,'constexpr std::size_t MAX_FILE_BYTES = HEADER_BYTES + payload_bytes(MAX_HIDDEN, NUM_FEATURES_KB);',
'''constexpr int EL_ROWS=44,EL_ACTIVE=6,EL_SCALE=127*64,EL_L1=16,EL_BUCKETS=2;
constexpr std::size_t EL_BYTES=std::size_t(EL_BUCKETS)*EL_ROWS*EL_L1*2;
constexpr std::size_t MAX_FILE_BYTES = HEADER_BYTES + payload_bytes(MAX_HIDDEN, NUM_FEATURES_KB)+EL_BYTES;
static_assert(std::int64_t(MAX_HIDDEN)*127*128+EL_ACTIVE*EL_SCALE<2147483647LL);''')
    h=one(h,'struct Network {','struct Network {\n  AlignedPtr<std::int16_t> el; // BTE0: 2x44x16, units 1/8128 of L1')
    h=one(h,'struct FeatureDelta {','int el_features(U64 white,U64 black,int wk,int bk,int persp,int* ids);\n\nstruct FeatureDelta {')
    h=one(h,'int evaluate(const Network&, const std::int16_t* stm_acc, const std::int16_t* nstm_acc, int bucket);',
'''int evaluate(const Network&, const std::int16_t* stm_acc, const std::int16_t* nstm_acc, int bucket);
int evaluate_el(const Network&, const std::int16_t* stm_acc, const std::int16_t* nstm_acc, int bucket,const std::int32_t* el);''')
    n=one(n,'// ------------------------------------------------------------------ file format',
'''// E0Lite: low-NPM geometry, not theoretical opposition or a tablebase.
int el_features(U64 white,U64 black,int wk,int bk,int persp,int* ids) {
  constexpr U64 FILE_A=0x0101010101010101ULL;
  if(wk<0||wk>=64||bk<0||bk>=64||__builtin_popcountll(white)>8||__builtin_popcountll(black)>8||
     ((white|black)&0xff000000000000ffULL)) return 0;
  auto dist=[](int a,int b) { return std::max(std::abs((a&7)-(b&7)),std::abs((a>>3)-(b>>3))); };
  const int df=std::abs((wk&7)-(bk&7)),dr=std::abs((wk>>3)-(bk>>3));
  int n=0;ids[n++]=dist(wk,bk);
  ids[n++]=8+(df==0&&dr==2?0:dr==0&&df==2?1:df==2&&dr==2?2:3);
  U64 pawns[2]={white,black};int kings[2]={wk,bk};
  for(int rel=0;rel<2;++rel) {
    int color=persp^rel,m[2]={8,8};
    U64 enemy=pawns[color^1],todo=pawns[color];
    while(todo) {
      int sq=__builtin_ctzll(todo);todo&=todo-1;
      int f=sq&7,r=sq>>3;
      U64 file=FILE_A<<f,adj=(f?FILE_A<<(f-1):0)|(f<7?FILE_A<<(f+1):0);
      U64 ahead=color==WHITE? (~U64(0)<<(8*(r+1))):((U64(1)<<(8*r))-1);
      if(!(enemy&(file|adj)&ahead)) {
        int goal=(color==WHITE?56:0)+f;
        for(int j=0;j<2;++j)m[j]=std::min(m[j],dist(kings[persp^j],goal));
      }
    }
    for(int j=0;j<2;++j)if(m[j]<8)ids[n++]=12+(2*rel+j)*8+m[j];
  }
  return n;
}

// ------------------------------------------------------------------ file format''')
    n=one(n,'constexpr std::size_t HEAD = 48;','constexpr std::size_t HEAD = 48;\n  const bool el=size>=HEAD && std::memcmp(data,"BTE0",4)==0;')
    n=one(n,'* 2 + n1 + floats * 4)', '* 2 + (el?EL_BYTES:0) + n1 + floats * 4)')
    n=one(n,'take(net->l0b, std::size_t(H));','''take(net->l0b, std::size_t(H));
  if(el) {
    take(net->el, EL_BYTES/2);
    for(std::size_t k=0;k<EL_BYTES/2;++k)
      if(std::abs(int(net->el[k]))>EL_SCALE)return fail("EL L1 weight exceeds bound");
  }''')
    n=one(n,'std::memcmp(data, "BTN4", 4) == 0) return load_deep','(std::memcmp(data, "BTN4", 4) == 0 || std::memcmp(data, "BTE0", 4)==0)) return load_deep')
    n=one(n,'__attribute__((target("avx2,fma,popcnt"))) static int evaluate_deep(const Network& net, const std::int16_t* stm, const std::int16_t* nstm, int bucket) {',
'''template<bool EL>
__attribute__((target("avx2,fma,popcnt"))) static int evaluate_deep(const Network& net, const std::int16_t* stm, const std::int16_t* nstm, int bucket,const std::int32_t* el=nullptr) {''')
    n=one(n,'  const __m256 scale = _mm256_set1_ps(1.0f / (127.0f * 64.0f)), one = _mm256_set1_ps(1.0f), fz = _mm256_setzero_ps();',
'''  if constexpr(EL) {
    s0=_mm256_add_epi32(s0,_mm256_load_si256(reinterpret_cast<const __m256i*>(el)));
    s1=_mm256_add_epi32(s1,_mm256_load_si256(reinterpret_cast<const __m256i*>(el+8)));
  }
  const __m256 scale = _mm256_set1_ps(1.0f / (127.0f * 64.0f)), one = _mm256_set1_ps(1.0f), fz = _mm256_setzero_ps();''')
    n=one(n,'if (n.deep) return evaluate_deep(n, s, o, b);','if (n.deep) return evaluate_deep<false>(n, s, o, b);')
    n=one(n,'}  // namespace bt::nnue',
'''int evaluate_el(const Network& n,const std::int16_t* s,const std::int16_t* o,int b,const std::int32_t* el) {
  return evaluate_deep<true>(n,s,o,b,el);
}
}  // namespace bt::nnue''')
    e=one(e,'  struct Change {',
'''  static constexpr int EL_CACHE=16;
  nnue::AlignedPtr<std::int32_t> el_acc_;
  U64 el_keys_[EL_CACHE][2]{};\n  std::uint16_t el_kings_[EL_CACHE]{};
  std::uint16_t el_valid_[EL_CACHE]{};
  const std::int32_t* el_sums(const Position& pos,int bucket,int stm);
  struct Change {''')
    c=one(c,'  top_ = 0;\n  if (net_) {','''  top_ = 0;
  std::memset(el_valid_,0,sizeof(el_valid_));el_acc_.reset();
  if (net_) {
    if(net_->el) el_acc_=nnue::aligned_array<std::int32_t>(std::size_t(EL_CACHE)*2*nnue::EL_BUCKETS*nnue::EL_L1);''')
    c=one(c,'int Evaluator::evaluate(const Position& pos) {',
'''const std::int32_t* Evaluator::el_sums(const Position& pos,int bucket,int stm) {
  U64 wp=pos.pieces(WHITE,PAWN),bp=pos.pieces(BLACK,PAWN);
  const int wk=pos.king_sq(WHITE),bk=pos.king_sq(BLACK);\n  const std::uint16_t kingkey=std::uint16_t(wk | (bk<<6));\n  U64 mixed=(wp*0x9e3779b97f4a7c15ULL)^std::rotl(bp*0xc2b2ae3d27d4eb4fULL,23)^(U64(kingkey)*0x94d049bb133111ebULL);
  int slot=int((mixed^(mixed>>32))&(EL_CACHE-1)),entry=stm*nnue::EL_BUCKETS+bucket;
  if(el_keys_[slot][0]!=wp||el_keys_[slot][1]!=bp||el_kings_[slot]!=kingkey) {
    el_valid_[slot]=0;el_keys_[slot][0]=wp;el_keys_[slot][1]=bp;el_kings_[slot]=kingkey;
  }
  auto* dst=el_acc_.get()+(std::size_t(slot)*2*nnue::EL_BUCKETS+entry)*nnue::EL_L1;
  if(!(el_valid_[slot]&(1u<<entry))) {
    int ids[nnue::EL_ACTIVE],n=nnue::el_features(wp,bp,wk,bk,stm,ids);
    for(int i=0;i<nnue::EL_L1;++i) dst[i]=0;
    for(int k=0;k<n;++k) {
      const auto* row=net_->el.get()+(std::size_t(bucket)*nnue::EL_ROWS+ids[k])*nnue::EL_L1;
      for(int i=0;i<nnue::EL_L1;++i)dst[i]+=row[i];
    }
    el_valid_[slot]|=std::uint16_t(1u<<entry);
  }
  return dst;
}
int Evaluator::evaluate(const Position& pos) {''')
    c=one(c,'  const int v = nnue::evaluate(*net_, acc_ptr(top_, stm), acc_ptr(top_, stm ^ 1), nnue::output_bucket(pos, net_->bucket_scheme));',
'''  const int bucket=nnue::output_bucket(pos,net_->bucket_scheme);
  int v;
  if(net_->el && bucket<nnue::EL_BUCKETS) {
    const auto* el=el_sums(pos,bucket,stm);
    v=nnue::evaluate_el(*net_,acc_ptr(top_,stm),acc_ptr(top_,stm^1),bucket,el);
    if(g_verify.load(std::memory_order_relaxed)) {
      alignas(32) std::int32_t ref[nnue::EL_L1]{};
      int ids[nnue::EL_ACTIVE],n=nnue::el_features(pos.pieces(WHITE,PAWN),pos.pieces(BLACK,PAWN),pos.king_sq(WHITE),pos.king_sq(BLACK),stm,ids);
      for(int i=0;i<nnue::EL_L1;++i)
        for(int k=0;k<n;++k) ref[i]+=int(net_->el[(std::size_t(bucket)*nnue::EL_ROWS+ids[k])*nnue::EL_L1+i]);
      if(std::memcmp(ref,el,sizeof(ref))!=0 || v!=nnue::evaluate_el(*net_,acc_ptr(top_,stm),acc_ptr(top_,stm^1),bucket,ref)) ++g_mismatches;
    }
  } else v=nnue::evaluate(*net_,acc_ptr(top_,stm),acc_ptr(top_,stm^1),bucket);''')
    for k,s in zip(PINS,(h,n,e,c)):
        paths[k].write_text(s);print(k,hashlib.sha256(paths[k].read_bytes()).hexdigest())
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('isolated_copy',type=pathlib.Path);patch(a.parse_args().isolated_copy)
