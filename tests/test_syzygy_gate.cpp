#include "syzygy.hpp"
#include "syzygy_coverage.hpp"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <iostream>
using namespace bt;
namespace fs=std::filesystem;
constexpr bool coverage_regression() {
  SyzygyRootCoverage coverage(3);
  if (!coverage.record(2) || !coverage.record(0)) return false;
  if (coverage.complete() || coverage.record(2) || coverage.record(-1) || coverage.record(3)) return false;
  if (!coverage.record(1) || !coverage.complete() || coverage.record(1)) return false;
  SyzygyRootCoverage empty(0), oversized(257);
  return !empty.complete() && !empty.record(0) && !oversized.complete() && !oversized.record(0);
}
static_assert(coverage_regression(), "root results must cover each legal move exactly once");
int main(int argc,char** argv){
  if(argc!=2) return 2;
  fs::path d=argv[1];
  if(!fs::create_directory(d)) return 2;
  auto write=[&](const char* n,std::initializer_list<unsigned char> bytes){
    std::ofstream f(d/n,std::ios::binary);
    for(auto b:bytes)f.put(char(b));
    for(int i=4;i<80;i++)f.put(0);
  };
  auto check=[](bool x){if(!x)throw std::runtime_error("syzygy gate failed");};
  std::string why;
  check(!syzygy_files_ok(d.string(),why));
  // Synthetic structural fixtures, not valid chess tablebases.
  write("KQvK.rtbw",{0x71,0xe8,0x23,0x5d});
  check(!syzygy_files_ok(d.string(),why));
  write("KQvK.rtbz",{0xd7,0x66,0x0c,0xa5});
  check(syzygy_files_ok(d.string(),why));
  write("KQvK.rtbz",{0,0,0,0});
  check(!syzygy_files_ok(d.string(),why));
  fs::remove_all(d);
  std::cout<<"4 structural gate tests passed\n";
}
