#pragma once
// Self-contained SHA-256 (FIPS 180-4), used to verify BTNN network files. Tested against Python's hashlib.
#include <array>
#include <cstddef>
#include <cstdint>

namespace bt {
class Sha256 {
 public:
  Sha256();
  void update(const void* data, std::size_t n);
  std::array<std::uint8_t, 32> finish();  // the object must not be used afterwards
  static std::array<std::uint8_t, 32> hash(const void* data, std::size_t n);

 private:
  void block(const std::uint8_t* p);
  std::uint32_t h_[8];
  std::uint8_t buf_[64];
  std::size_t buf_len_ = 0;
  std::uint64_t total_ = 0;
};
}  // namespace bt

