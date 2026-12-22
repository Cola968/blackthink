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

  // Hybrid mode (experiment H, docs/V0.5/STRENGTH-PLAN.md): evaluate() returns classical + network, for a network trained on the residual
  // label - classical. Off by default; without a network it has no effect.
  void set_hybrid(bool on) { hybrid_ = on; }
  bool hybrid() const { return hybrid_; }
  // Experimental, default off. Defer feature-row updates until an accumulator is needed.
  void set_lazy_accumulator(bool on) { lazy_accumulator_ = on; }
  bool lazy_accumulator() const { return lazy_accumulator_; }
  // Test support: when on, every evaluate() compares the incremental accumulators with a full recomputation and counts mismatches.
  static void set_verify(bool on);
  // Benchmark switch: off = every king-bucket change recomputes from the bias (no Finny reuse). Process-wide, default on; results are identical either way.
  static void set_finny(bool on);
  static long verify_mismatches();

  void reset(const Position& root);          // full refresh; clears the stack
  void push(const Position& before, Move m); // call BEFORE Position::make(m)
  void push_null();                          // call with Position::make_null (features do not change)
  void pop();                                // call with unmake / unmake_null
  int evaluate(const Position& pos) const;   // side to move's point of view, centipawns

  // Test support: recompute the top accumulators from `pos` and compare bit for bit.
  bool top_matches_refresh(const Position& pos) const;
  int depth() const { return top_; }
  // Experimental lazy-path counters: nonzero only when the opt-in lazy path actually defers/materializes work.
  long lazy_deferred_updates() const { return lazy_deferred_updates_; }
  long lazy_materializations() const { return lazy_materializations_; }
  long lazy_null_aliases() const { return lazy_null_aliases_; }
  // BT-A2 statistics (tests/benchmarks): king moves that needed a refresh, and how many of them were answered by a Finny-table update.
  long refreshes() const { return refreshes_; }
  long finny_hits() const { return finny_hits_; }
  const std::int16_t* top_acc(int perspective) const { return accumulator_at(top_, perspective); }

 private:
  struct Frame {
    nnue::FeatureDelta delta[2];
    int source[2] = {0, 0};
    bool ready[2] = {false, false};
    bool eval_ready[2] = {false, false};
    int raw_eval[2] = {0, 0};
  };
  const std::int16_t* materialize(int idx, int perspective) const;
  const std::int16_t* accumulator_at(int idx, int perspective) const {
    return lazy_accumulator_ ? materialize(idx, perspective) : acc_ptr(idx, perspective);
  }
  std::int16_t* acc_ptr(int idx, int persp) const {
    return const_cast<std::int16_t*>(stack_.get()) + (std::size_t(idx) * 2 + persp) * hidden_;
  }
  // Finny tables (BT-A2): per perspective and (king bucket, mirror) slot the accumulator of the last refresh and the piece bitboards it
  // was computed for; a king-bucket change updates that entry by the piece difference instead of summing up to 32 rows from scratch.
  void finny_refresh(int persp, const U64* bb, int ksq, std::int16_t* dst);
  static constexpr int FINNY_SLOTS = 16;
  nnue::AlignedPtr<std::int16_t> finny_acc_;   // [2][FINNY_SLOTS][hidden]
  U64 finny_bb_[2][FINNY_SLOTS][12]{};
  bool finny_valid_[2][FINNY_SLOTS]{};
  long refreshes_ = 0, finny_hits_ = 0;
  long lazy_deferred_updates_ = 0, lazy_null_aliases_ = 0;
  mutable long lazy_materializations_ = 0;
  std::shared_ptr<const nnue::Network> net_;
  nnue::AlignedPtr<std::int16_t> stack_;
  int hidden_ = 0;
  int top_ = 0;
  bool hybrid_ = false;
  bool lazy_accumulator_ = false;
  static constexpr int STACK_SIZE = 256;  // > MAX_PLY + quiescence depth margin
  mutable Frame frames_[STACK_SIZE];
};
}  // namespace bt
