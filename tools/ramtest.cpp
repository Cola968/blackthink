// In-OS RAM stress/verify (not a replacement for a boot-time memtest): N threads, each owns a block of GB; per pass: write a pattern, read back, compare.
// Patterns: all-zeros, all-ones, 0x55.., 0xAA.., walking-one (per 64-bit word position), address-in-address, xorshift random (seeded, regenerated for verify), inverted random.
// Any mismatch is reported with the physical-process virtual address and counted. Usage: ramtest.exe <GB total> <minutes> <threads>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <vector>
#include <thread>
#include <atomic>
#include <chrono>
#include <windows.h>
using u64 = uint64_t;
static std::atomic<u64> errors{0}, checked{0}; static std::atomic<bool> stop{false};
static inline u64 xs(u64& s) { s ^= s << 13; s ^= s >> 7; s ^= s << 17; return s; }
static void report(u64* p, u64 got, u64 exp) { u64 n = errors++; if (n < 50) std::printf("MISMATCH at %p got %016llx expected %016llx xor %016llx\n", (void*)p, (unsigned long long)got, (unsigned long long)exp, (unsigned long long)(got ^ exp)); }
static void pass(u64* b, size_t n, int kind, u64 seed) {
  u64 s = seed | 1;
  for (size_t i = 0; i < n; ++i) {
    u64 v; switch (kind) { case 0: v = 0; break; case 1: v = ~0ull; break; case 2: v = 0x5555555555555555ull; break; case 3: v = 0xAAAAAAAAAAAAAAAAull; break; case 4: v = 1ull << (i & 63); break; case 5: v = (u64)(uintptr_t)(b + i); break; case 6: v = xs(s); break; default: v = ~xs(s); }
    b[i] = v;
  }
  MemoryBarrier(); s = seed | 1;
  for (size_t i = 0; i < n; ++i) {
    u64 e; switch (kind) { case 0: e = 0; break; case 1: e = ~0ull; break; case 2: e = 0x5555555555555555ull; break; case 3: e = 0xAAAAAAAAAAAAAAAAull; break; case 4: e = 1ull << (i & 63); break; case 5: e = (u64)(uintptr_t)(b + i); break; case 6: e = xs(s); break; default: e = ~xs(s); }
    u64 g = *(volatile u64*)(b + i); if (g != e) report(b + i, g, e);
  }
  checked += n;
}
int main(int argc, char** argv) {
  double gb = argc > 1 ? atof(argv[1]) : 4; double mins = argc > 2 ? atof(argv[2]) : 1; int th = argc > 3 ? atoi(argv[3]) : 8;
  size_t per = (size_t)(gb * (1ull << 30) / th / 8); std::vector<u64*> blk(th);
  for (int t = 0; t < th; ++t) { blk[t] = (u64*)VirtualAlloc(nullptr, per * 8, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE); if (!blk[t]) { std::printf("alloc failed\n"); return 2; } }
  auto t0 = std::chrono::steady_clock::now(); std::vector<std::thread> ts;
  for (int t = 0; t < th; ++t) ts.emplace_back([&, t] { int pass_no = 0; while (!stop) { for (int k = 0; k < 8 && !stop; ++k) pass(blk[t], per, k, 0x9E3779B97F4A7C15ull * (t + 1) + pass_no); ++pass_no; } });
  while (std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count() < mins * 60) { std::this_thread::sleep_for(std::chrono::seconds(30)); std::printf("[%.1f min] words verified %.3g errors %llu\n", std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count() / 60, (double)checked.load(), (unsigned long long)errors.load()); std::fflush(stdout); }
  stop = true; for (auto& x : ts) x.join();
  std::printf("RESULT %s: GB %.1f threads %d minutes %.1f words verified %.3g errors %llu\n", errors ? "FAIL" : "PASS", gb, th, mins, (double)checked.load(), (unsigned long long)errors.load()); return errors ? 1 : 0;
}
