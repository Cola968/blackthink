// AG06 original, isolated analytical prototype. No Blackthink integration or copied engine code.
// H512/QB=256 safety proof: every 32-bit lane handles at most 64 terms.
#include <immintrin.h>
#include <array>
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <random>
#include <limits>
#include <stdexcept>
constexpr int H=512, QA=255, SCALE=400;
constexpr int64_t LaneMax=int64_t(H/8)*QA*QA*512;
static_assert(LaneMax<=std::numeric_limits<int32_t>::max());
using Vec=std::array<int16_t,H>;
int64_t scalar(const Vec&a,const Vec&w){
    int64_t s=0; for(int i=0;i<H;++i){int64_t c=std::clamp<int>(a[i],0,QA);s+=c*c*w[i];}return s;
}
int64_t direct32(const Vec&a,const Vec&w){
    __m256i acc=_mm256_setzero_si256();
    for(int i=0;i<H;i+=8){
        auto v=_mm256_cvtepi16_epi32(_mm_loadu_si128(reinterpret_cast<const __m128i*>(a.data()+i)));
        auto weights=_mm256_cvtepi16_epi32(_mm_loadu_si128(reinterpret_cast<const __m128i*>(w.data()+i)));
        v=_mm256_min_epi32(_mm256_max_epi32(v,_mm256_setzero_si256()),_mm256_set1_epi32(QA));
        acc=_mm256_add_epi32(acc,_mm256_mullo_epi32(_mm256_mullo_epi32(v,v),weights));
    }
    alignas(32) int32_t lanes[8];_mm256_store_si256(reinterpret_cast<__m256i*>(lanes),acc);
    int64_t s=0;for(auto x:lanes)s+=x;return s;
}
int cp(int64_t s,int64_t b,int qb){
    return int(std::clamp<int64_t>((s+b)*SCALE/(int64_t(QA)*QA*qb),-20000,20000));
}
int main(){
    std::mt19937 gen(20261225);
    std::uniform_int_distribution<int> act(-32768,32767),oldw(-128,128),finew(-512,512),bias(-10000000,10000000);
    Vec a{},b{},x{},y{},u{},v{};
    int parity=0,neutral=0; 
    for(int t=0;t<4096;++t){
        for(int i=0;i<H;++i){a[i]=act(gen);b[i]=act(gen);x[i]=oldw(gen);y[i]=oldw(gen);}
        int64_t d=bias(gen),s=scalar(a,x)+scalar(b,y);
        for(int k: {2,4}){
            for(int i=0;i<H;++i){u[i]=k*x[i];v[i]=k*y[i];}
            auto wide=direct32(a,u)+direct32(b,v);
            if(wide!=s*k||cp(wide,d*k,64*k)!=cp(s,d,64))throw std::runtime_error("neutral failure");
            ++neutral;
        }
        for(int i=0;i<H;++i){u[i]=finew(gen);v[i]=finew(gen);}
        if(direct32(a,u)!=scalar(a,u)||direct32(b,v)!=scalar(b,v))throw std::runtime_error("parity failure");
        parity+=2;
    }
    for(int16_t wsign: {int16_t(512),int16_t(-512),int16_t(0)}){a.fill(255);x.fill(wsign);if(scalar(a,x)!=direct32(a,x))throw std::runtime_error("adversarial failure");++parity;}
    std::cout<<"{\"H\":"<<H<<",\"max_abs_fine_weight\":512,\"lanemax\":"<<LaneMax<<",\"int32_max\":"<<std::numeric_limits<int32_t>::max()<<",\"neutral_eval_checks\":"<<neutral<<",\"direct32_scalar_checks\":"<<parity<<",\"status\":\"PASS\",\"scope\":\"synthetic functional proof, not integrated and not timed\"}\n";
}
