#pragma once
#include "types.hpp"
// BMI2 sliding attack lookup; opt-in with BT_EXPERIMENTAL_PEXT and BMI2.
// The full-occupancy blockers and inclusive first blocker match ray walks.
// Immutable function-local tables are initialized once, safely across threads.
#if defined(BT_EXPERIMENTAL_PEXT) && defined(__BMI2__) && (defined(__x86_64__) || defined(_M_X64))
#include <immintrin.h>
#include <array>
#include <vector>
#include <cstddef>
namespace bt::sliding {
inline constexpr bool enabled = true;
struct Table {
  std::array<U64,64> masks{};
  std::array<std::size_t,64> offsets{};
  std::vector<U64> attacks;
  explicit Table(bool bishop) {
    constexpr int df[8]={1,-1,1,-1,1,-1,0,0};
    constexpr int dr[8]={1,1,-1,-1,0,0,1,-1};
    const int start=bishop?0:4,end=start+4;
    auto inside=[](int f,int r){return f>=0&&f<8&&r>=0&&r<8;};
    for(int sq=0;sq<64;++sq){
      U64 mask=0;
      for(int d=start;d<end;++d){
        int f=sq%8+df[d],r=sq/8+dr[d];
        // Last edge square cannot change attacks before it, so omit it.
        while(inside(f,r)&&inside(f+df[d],r+dr[d])){
          mask|=U64(1)<<(8*r+f);f+=df[d];r+=dr[d];
        }
      }
      masks[sq]=mask; offsets[sq]=attacks.size();
      const unsigned n=1u<<__builtin_popcountll(mask);
      for(unsigned i=0;i<n;++i){
        U64 occ=_pdep_u64(i,mask),a=0;
        for(int d=start;d<end;++d){
          int f=sq%8+df[d],r=sq/8+dr[d];
          while(inside(f,r)){
            U64 bit=U64(1)<<(r*8+f);a|=bit;
            if(occ&bit)break;
            f+=df[d];r+=dr[d];
          }
        }
        attacks.push_back(a);
      }
    }
  }
  U64 get(int sq,U64 occ) const {
    return attacks[offsets[sq]+_pext_u64(occ,masks[sq])];
  }
};
inline const Table& rook_table(){static const Table t(false);return t;}
inline const Table& bishop_table(){static const Table t(true);return t;}
inline U64 rook(int sq,U64 occ){return rook_table().get(sq,occ);}
inline U64 bishop(int sq,U64 occ){return bishop_table().get(sq,occ);}
}
#elif defined(BT_EXPERIMENTAL_BSCAN)
#include <array>
#include <bit>
namespace bt::sliding {
inline constexpr bool enabled = true;
// 4 KiB ray masks; nearest blocker by bit scan, no occupancy-index table.
inline constexpr auto rays=[] {
    constexpr int df[8]={1,-1,1,-1,1,-1,0,0};
    constexpr int dr[8]={1,1,-1,-1,0,0,1,-1};
    std::array<std::array<U64,64>,8> a{};
    for(int d=0;d<8;++d)for(int sq=0;sq<64;++sq)
      for(int f=sq%8+df[d],r=sq/8+dr[d];f>=0&&f<8&&r>=0&&r<8;f+=df[d],r+=dr[d])a[d][sq]|=U64(1)<<(r*8+f);
    return a;
}();
template<int D> inline U64 ray(int sq,U64 occ){
    U64 a=rays[D][sq],b=a&occ;
    if(b){
      constexpr bool forward=D==0||D==1||D==4||D==6;
      const int first=forward?std::countr_zero(b):63-std::countl_zero(b);
      a^=rays[D][first];
    }
    return a;
}
inline U64 bishop(int sq,U64 occ){return ray<0>(sq,occ)|ray<1>(sq,occ)|ray<2>(sq,occ)|ray<3>(sq,occ);}
inline U64 rook(int sq,U64 occ){return ray<4>(sq,occ)|ray<5>(sq,occ)|ray<6>(sq,occ)|ray<7>(sq,occ);}
}
#else
namespace bt::sliding {
inline constexpr bool enabled = false;
// Fallback is intentionally not called: callers retain original ray code.
inline U64 rook(int,U64){return 0;}
inline U64 bishop(int,U64){return 0;}
}
#endif
