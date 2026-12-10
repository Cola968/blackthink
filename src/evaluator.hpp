#pragma once
// Evaluator abstraction (docs/NNUE_INTERFACE.md, docs/V0.5/CONTRACT.md section 4).
// Without a network every call is a no-op or the classical evaluation, so the search behaves exactly as before.
// With a network it keeps one accumulator pair per ply and updates it incrementally.
#include <cstdint>
#include <memory>
#include <vector>
#include "eval.hpp"
#include "nnue.hpp"

namespace bt {
class Evaluator {
 public:
  Evaluator() = default;
  // nullptr = classical evaluation. Not to be called during a search.
  void set_network(std::shared_ptr<const nnue::Network> net);
  bool uses_network() const { return net_ != nullptr; }
  const nnue::Network* network() const { return net_.get(); }
  std::shared_ptr<const nnue::Network> network_shared() const { return net_; }

  // Hybrid mode (experiment H, docs/V0.5/STRENGTH-PLAN.md): evaluate() returns classical + network, for a network trained on the residual
  // label - classical. Off by default; without a network it has no effect.
  void set_hybrid(bool on) { hybrid_ = on; }
  bool hybrid() const { return hybrid_; }
  // Test support: when on, every evaluate() compares the incremental accumulators with a full recomputation and counts mismatches.
  static void set_verify(bool on);
  static long verify_mismatches();

  void reset(const Position& root);          // full refresh; clears the stack
  void push(const Position& before, Move m); // call BEFORE Position::make(m)
  void push_null();                          // call with Position::make_null (features do not change)
  void pop();                                // call with unmake / unmake_null
  int evaluate(const Position& pos) const;   // side to move's point of view, centipawns

  // Test support: recompute the top accumulators from `pos` and compare bit for bit.
  bool top_matches_refresh(const Position& pos) const;
  int depth() const { return top_; }
  const std::int16_t* top_acc(int perspective) const { return acc_ptr(top_, perspective); }

 private:
  std::int16_t* acc_ptr(int idx, int persp) const {
    return const_cast<std::int16_t*>(stack_.get()) + (std::size_t(idx) * 2 + persp) * hidden_;
  }
  std::shared_ptr<const nnue::Network> net_;
  nnue::AlignedPtr<std::int16_t> stack_;
  int hidden_ = 0;
  int top_ = 0;
  bool hybrid_ = false;
  static constexpr int STACK_SIZE = 256;  // > MAX_PLY + quiescence depth margin
};
}  // namespace bt
