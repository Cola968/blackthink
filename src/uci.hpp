#pragma once
#include <iosfwd>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <vector>
#include "search.hpp"
#include "kbnk_root.hpp"

namespace bt {
constexpr const char* ENGINE_NAME = "Blackthink 0.6.0";

struct UciTestAccess;  // test-only friend for persistent Lazy-SMP state regressions

class Uci {
  friend struct UciTestAccess;
 public:
  explicit Uci(std::ostream& out) : out_(out) {}
  ~Uci();
  // Handles one command line; returns false after "quit".
  bool command(const std::string& line);
  // Reads commands until "quit" or end of input.
  void loop(std::istream& in);
  // Blocks until a running search has printed its bestmove (used by tests).
  void wait();

 private:
  void send(const std::string& s);
  void cmd_position(std::istringstream& is);
  void cmd_go(std::istringstream& is);
  void cmd_setoption(std::istringstream& is);
  void stop_search();

  std::ostream& out_;
  std::mutex out_mtx_;
  Position pos_;
  KbnkRoot kbnk_root_;
  std::vector<U64> history_;  // keys of positions before pos_
  Search search_;
  std::vector<std::unique_ptr<Search>> helpers_;  // Lazy SMP helper searches (Threads - 1), each with its own heuristics and evaluator state
  int threads_ = 1;
  std::thread thread_;
  int move_overhead_ = 30;
  std::shared_ptr<const nnue::Network> net_;  // null = classical evaluation
  std::string autoload_warn_;  // set when the release autoload of blackthink.bnn did not give a network; reported once as 'info string' at the first isready
};

// Fixed-depth search over a built-in position set; prints node totals (deterministic).
std::uint64_t bench(std::ostream& out, int depth, std::shared_ptr<const nnue::Network> net = nullptr, const SearchParams* params = nullptr);  // params: UCI-configured search options (null = defaults)
}  // namespace bt
