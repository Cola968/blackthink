#pragma once
#include <array>

namespace bt {
// A successful root probe must return each legal move exactly once.
class SyzygyRootCoverage {
 public:
  explicit constexpr SyzygyRootCoverage(int expected) : expected_(expected) {}
  constexpr bool record(int index) {
    if (!valid() || index < 0 || index >= expected_ || seen_[index]) return false;
    seen_[index] = true;
    ++count_;
    return true;
  }
  constexpr bool complete() const { return valid() && count_ == expected_; }

 private:
  constexpr bool valid() const { return expected_ > 0 && expected_ <= int(seen_.size()); }
  std::array<bool, 256> seen_{};
  int expected_;
  int count_ = 0;
};
}  // namespace bt
