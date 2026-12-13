#pragma once
#include <chrono>
#include <filesystem>
#include <fstream>
#include <thread>
#include <vector>
#include "btdata_native.hpp"

namespace bt::data {
// Single writer per directory. Completed blocks are immutable; incomplete ones
// are intentionally left for diagnosis. Resume assigns a fresh block ID and
// resubmits only game IDs absent from completed ledgers.
class Blocks {
  using Path = std::filesystem::path;
  Path root_, tmp_, final_;
  std::ofstream streams_[2], ledger_;
  std::uint64_t seed_, block_, limit_, games_ = 0;
  unsigned val_;
  std::uint32_t last_ = 0;
  bool seen_ = false;
  void open() {
    final_ = root_ / ("block-" + std::to_string(block_));
    tmp_ = root_ / ("block-" + std::to_string(block_) + ".partial");
    if (std::filesystem::exists(final_) || !std::filesystem::create_directory(tmp_))
      throw std::runtime_error("refusing existing block");
    streams_[0].open(tmp_/"train.btd", std::ios::binary);
    streams_[1].open(tmp_/"validation.btd", std::ios::binary);
    ledger_.open(tmp_/"games.tsv", std::ios::binary);
    if (!streams_[0] || !streams_[1] || !ledger_) throw std::runtime_error("block open failed");
  }
 public:
  Blocks(Path root, std::uint64_t seed, unsigned val, std::uint64_t start, std::uint64_t limit)
      : root_(std::move(root)), seed_(seed), block_(start), limit_(limit), val_(val) {
    if (!limit || val == 0 || val >= 100) throw std::invalid_argument("block config");
    std::filesystem::create_directories(root_);
  }
  void add(std::uint32_t game, int winner, std::vector<Record>& rows, const std::string& reason) {
    if (seen_ && game <= last_) throw std::runtime_error("game IDs must increase within worker");
    if (!games_) open();
    const unsigned split = validation(seed_, game, val_);
    if (winner == -2) rows.clear(); // unfinished: no invented WDL
    for (auto& row : rows) {
      set_result(row, winner);
      streams_[split].write(reinterpret_cast<const char*>(row.data()), row.size());
    }
    ledger_ << game << '\t' << split << '\t' << winner << '\t' << rows.size() << '\t' << reason << '\n';
    if (!streams_[split] || !ledger_) throw std::runtime_error("block write failed");
    seen_ = true; last_ = game;
    if (++games_ >= limit_) commit();
  }
  void commit() {
    if (!games_) return;
    for (auto& s : streams_) { s.close(); if (!s) throw std::runtime_error("block close failed"); }
    ledger_.close(); if (!ledger_) throw std::runtime_error("ledger close failed");
    // Same-volume publication. Not a power-loss durability guarantee;
    // downstream verifies completed blocks and ledger before reuse.
    std::error_code ec;
    for (int i = 0; i < 10; ++i) {
      if (std::filesystem::exists(final_)) throw std::runtime_error("block already published");
      std::filesystem::rename(tmp_, final_, ec);
      if (!ec) { ++block_; games_ = 0; return; }
      std::this_thread::sleep_for(std::chrono::milliseconds(20 * (1 << (i < 5 ? i : 5))));
    }
    throw std::filesystem::filesystem_error("block publish failed", tmp_, final_, ec);
  }
};
} // namespace bt::data
