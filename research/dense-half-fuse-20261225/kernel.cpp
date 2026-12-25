#include "nnue.hpp"
#include <iostream>
#include <random>
#include <chrono>
#include <ctime>
#include <array>
#include <stdexcept>
using namespace bt;
int main(int argc,char**argv){
 if(argc!=2)return 2;std::string err;auto n=nnue::load_file(argv[1],err);if(!n||n->hidden!=512||!nnue::avx2_supported())throw std::runtime_error("load");
 std::mt19937 rng(91417);std::array<std::array<std::int16_t,512>,256> a,b;
 for(int i=0;i<256;i++)for(int j=0;j<512;j++){a[i][j]=(i==0?255:i==1?-32768:i==2?32767:std::int16_t(int(rng()%2048)-1024));b[i][j]=(i==0?255:i==1?32767:i==2?-32768:std::int16_t(int(rng()%2048)-1024));}
 long long checksum=0;for(int i=0;i<256;i++)for(int k=0;k<8;k++){int s=nnue::evaluate_scalar(*n,a[i].data(),b[i].data(),k),v=nnue::evaluate_avx2(*n,a[i].data(),b[i].data(),k);if(s!=v)throw std::runtime_error("parity");checksum+=v;}
 timespec t0,t1;clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&t0);auto wall=std::chrono::steady_clock::now();long long acc=0;
 for(int i=0;i<2000000;i++)acc+=nnue::evaluate_avx2(*n,a[i&255].data(),b[(i*13)&255].data(),(i>>8)&7);
 clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&t1);auto ws=std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now()-wall).count();
 std::cout<<"PARITY "<<2048<<" "<<checksum<<" "<<acc<<" "<<((t1.tv_sec-t0.tv_sec)*1000000000LL+t1.tv_nsec-t0.tv_nsec)<<" "<<ws<<"\n";
}
