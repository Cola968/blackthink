#!/usr/bin/env python3
"""P0 fused SIMD stage; apply only to exact original isolated P0 source copy.
No compile, run, training or I/O outside supplied copy.
"""
import argparse,hashlib,pathlib
PINS={
 'nnue.hpp':'49c4790428fd1ed9dad696086282e320130fc78e123b354d07db0037fc580754',
 'nnue.cpp':'656fc141ae0e71b29461328c06f49c4f9d05636352f04ae94a25014d5956ab90',
 'evaluator.hpp':'0ed07b2813e17b5c67b3c48733ad843bff3c742a3e44a96bac44ee8f1896c3c8',
 'evaluator.cpp':'530f48992b5a28a5f51b6208846dee325ebae3bd0705b81f552509412078d732'}
def one(s,a,b):
    if s.count(a)!=1:raise RuntimeError('anchor count '+str(s.count(a))+': '+a[:80])
    return s.replace(a,b)
def patch(root):
    root=root.resolve()
    if not root.name.startswith('p0-isolated-fused-'):raise ValueError('copy basename must begin p0-isolated-fused-')
    paths={k:root/'src'/k for k in PINS}
    for k,p in paths.items():
        if hashlib.sha256(p.read_bytes()).hexdigest()!=PINS[k]:raise ValueError('wrong source '+k)
    h,n,e,c=(paths[k].read_text() for k in PINS)
    h=one(h,'int evaluate(const Network&, const std::int16_t* stm_acc, const std::int16_t* nstm_acc, int bucket);',
'''int evaluate(const Network&, const std::int16_t* stm_acc, const std::int16_t* nstm_acc, int bucket);
// BTP0 only, same aligned accumulator add then clip; no intermediate dense sum.
int evaluate_p0(const Network&, const std::int16_t* stm_acc, const std::int16_t* nstm_acc,
                const std::int16_t* stm_pawns, const std::int16_t* nstm_pawns, int bucket);''')
    n=one(n,'__attribute__((target("avx2,fma,popcnt"))) static int evaluate_deep(const Network& net, const std::int16_t* stm, const std::int16_t* nstm, int bucket) {',
'''template<bool P0>
__attribute__((target("avx2,fma,popcnt"))) static int evaluate_deep(const Network& net, const std::int16_t* stm, const std::int16_t* nstm, int bucket,
                                                     const std::int16_t* stm_pawns=nullptr, const std::int16_t* nstm_pawns=nullptr) {''')
    n=one(n,'    const std::int16_t* a = side ? nstm : stm;\n    std::uint8_t* out = x + side * half;',
'''    const std::int16_t* a = side ? nstm : stm;
    const std::int16_t* p = side ? nstm_pawns : stm_pawns;
    std::uint8_t* out = x + side * half;''')
    n=one(n,'''        const __m256i u = _mm256_min_epi16(_mm256_max_epi16(_mm256_load_si256(reinterpret_cast<const __m256i*>(a + o)), zero), qa);
        const __m256i v = _mm256_min_epi16(_mm256_load_si256(reinterpret_cast<const __m256i*>(a + half + o)), qa);  // negative values are cut by packus
        return _mm256_mulhi_epi16(_mm256_slli_epi16(u, 7), v);''',
'''        __m256i u = _mm256_load_si256(reinterpret_cast<const __m256i*>(a + o));
        __m256i v = _mm256_load_si256(reinterpret_cast<const __m256i*>(a + half + o));
        if constexpr(P0) {
          // BTP0 loader proves signed int16 final bound, same wrap16 addition as old scratch.
          u = _mm256_add_epi16(u, _mm256_load_si256(reinterpret_cast<const __m256i*>(p + o)));
          v = _mm256_add_epi16(v, _mm256_load_si256(reinterpret_cast<const __m256i*>(p + half + o)));
        }
        u = _mm256_min_epi16(_mm256_max_epi16(u, zero), qa);
        v = _mm256_min_epi16(v, qa);  // negative values are cut by packus
        return _mm256_mulhi_epi16(_mm256_slli_epi16(u, 7), v);''')
    n=one(n,'if (n.deep) return evaluate_deep(n, s, o, b);','if (n.deep) return evaluate_deep<false>(n, s, o, b);')
    n=one(n,'}  // namespace bt::nnue',
'''int evaluate_p0(const Network& n,const std::int16_t* s,const std::int16_t* o,
                const std::int16_t* sp,const std::int16_t* op,int b) {
  // Deep BTP0 only. Old BTN4 still has its compile-time specialization with no extra loads.
  return evaluate_deep<true>(n,s,o,b,sp,op);
}
}  // namespace bt::nnue''')
    c=one(c,'''    alignas(64) std::int16_t sum[2][nnue::MAX_HIDDEN];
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
    v=nnue::evaluate(*net_,sum[stm],sum[stm^1],nnue::output_bucket(pos,net_->bucket_scheme));''',
'''    const auto* pawns=pawn_sums(pos);
    const int bucket=nnue::output_bucket(pos,net_->bucket_scheme);
    v=nnue::evaluate_p0(*net_,acc_ptr(top_,stm),acc_ptr(top_,stm^1),
                        pawns+stm*hidden_,pawns+(stm^1)*hidden_,bucket);
    if(g_verify.load(std::memory_order_relaxed)) {
      // Only diagnostic mode creates the full sums. Verify every lane widened
      // against independent full feature reconstruction, and then compare the old
      // non-P0 pack+deep path against the fused path's final integer score.
      alignas(64) std::int16_t sum[2][nnue::MAX_HIDDEN];
      for(int p=0;p<2;++p) {
        const auto* a=acc_ptr(top_,p);const auto* b=pawns+p*hidden_;
        int ids[nnue::P0_MAX_ACTIVE], f[64];
        int n=nnue::p0_features(pos.pieces(WHITE,PAWN),pos.pieces(BLACK,PAWN),p,ids);
        int nf=nnue::active_features(pos,p,f,net_->king_buckets(),net_->mirrored);
        bool mismatch=false;
        for(int i=0;i<hidden_;++i) {
          int val=net_->l0b[i];
          for(int k=0;k<nf;++k) val+=int(net_->l0w[std::size_t(f[k])*hidden_+i]);
          for(int k=0;k<n;++k) val+=int(net_->p0[std::size_t(ids[k])*hidden_+i]);
          sum[p][i]=std::int16_t(int(a[i])+int(b[i]));
          if(val!=int(sum[p][i])) mismatch=true;
        }
        if(mismatch) ++g_mismatches;
      }
      if(v!=nnue::evaluate(*net_,sum[stm],sum[stm^1],bucket)) ++g_mismatches;
    }''')
    for k,s in zip(PINS,(h,n,e,c)):
        if k!='evaluator.hpp':paths[k].write_text(s)
        print(k,hashlib.sha256(paths[k].read_bytes()).hexdigest())
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('isolated_copy',type=pathlib.Path);patch(a.parse_args().isolated_copy)
