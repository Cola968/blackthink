#pragma once
#include <atomic>
#include <chrono>
#include <functional>
#include <string>
#include <vector>
#include "evaluator.hpp"
#include "movegen.hpp"
#include "tt.hpp"

namespace bt {
constexpr int MAX_PLY = 128;
constexpr int VALUE_INF = 32001;
constexpr int VALUE_MATE = 32000;
constexpr int VALUE_MATE_BOUND = VALUE_MATE - MAX_PLY;  // |score| >= this means forced mate

struct Limits {
  int depth = MAX_PLY - 1;
  std::uint64_t nodes = 0;  // 0 = unlimited
  int movetime = -1;        // ms, -1 = unset
  int time[2] = {-1, -1};   // wtime, btime in ms
  int inc[2] = {0, 0};
  int movestogo = 0;
  bool infinite = false;
  bool ponder = false;
  int move_overhead = 30;   // ms reserved for GUI/communication lag
  int mate = 0;             // "go mate N": search until a mate in N is found (depth-capped)
  std::vector<Move> searchmoves;  // restrict root moves; empty = all
};

struct SearchResult {
  Move best;
  Move ponder;  // second PV move, if any
  int score = 0;
  int depth = 0;
  std::uint64_t nodes = 0;
  std::vector<Move> pv;
};

// Search constants that experiment S (docs/V0.5/STRENGTH-PLAN.md) varies. The defaults are the V0.4 values: with defaults the search is
// bit-identical to before (bench 5 = 55472).
constexpr int CORR_SIZE = 16384;  // entries per correction-history table

struct SearchParams {
  int rfp_margin = 80, rfp_max_depth = 6;  // reverse futility: static_eval - margin*depth >= beta, depth <= max
  int nmp_base = 3, nmp_div = 6, nmp_min_depth = 3;  // null move: R = base + depth/div, from depth min
  int lmr_base = 75, lmr_div = 225;        // LMR reduction = base/100 + ln(depth)*ln(move)/(div/100)
  int asp_delta = 25;                      // aspiration window half width
  // Experiment S2 (re-test of the V0.4 techniques under NNUE, docs/V0.5/STRENGTH-PLAN.md): all off = the accepted V0.4 search.
  int hist_gravity = 0;  // history with gravity + malus for quiets tried before a cutoff (V0.4 `hist`)
  int cont_hist = 0;     // continuation history (1 and 2 plies back) in ordering (V0.4 `cont`; needs hist_gravity)
  int lmr_hist = 0;      // history-dependent LMR (V0.4 `lmrh`; needs hist_gravity)
  int corr_hist = 0;     // correction history of the static evaluation used for pruning decisions (V0.4 `corr`)
  int tt_prefetch = 0;  // optional shared-table prefetch
  int smp_diversity = 0; // variation of helper aspiration windows only
  int adaptive_time = 0; // experimental score-drop / best-move stability clock allocation
  int lmr_adapt = 0;     // adaptive LMR: one ply more when the static evaluation is not improving, one less when it is
};

class Search {
 public:
  explicit Search(std::size_t hash_mb = TranspositionTable::DEFAULT_MB) : tt(hash_mb) { apply_params(); }
  SearchParams params;
  void apply_params();  // rebuilds the LMR table; call after changing `params` (between searches only)
  using InfoFn = std::function<void(const std::string&)>;

  // history: Zobrist keys of all game positions *before* `pos` (oldest first); used for
  // repetition detection. `info` receives UCI "info ..." lines; may be empty.
  SearchResult run(const Position& pos, const std::vector<U64>& history, const Limits& limits,
                   InfoFn info = {});

  std::atomic<bool> stop{false};     // set to abort as soon as possible
  std::atomic<bool> pondering{false};  // while true, the clock is not enforced
  void ponderhit();                    // switch from pondering to normal timed search

  // Resets heuristics and the transposition table between games (ucinewgame).
  void clear();
  TranspositionTable tt;
  // Shared table and stop signal are configured only between searches.
  void configure_parallel(TranspositionTable* table, int worker, const std::atomic<bool>* cancel = nullptr) {
    shared_tt_ = table; worker_id_ = worker; cancel_ = cancel;
  }
  // Evaluation: classical by default; a loaded network switches to NNUE. Only between searches.
  Evaluator ev_;

 private:
  TranspositionTable* shared_tt_ = nullptr;
  int worker_id_ = 0;
  const std::atomic<bool>* cancel_ = nullptr;
  TranspositionTable& table() { return shared_tt_ ? *shared_tt_ : tt; }
  int negamax(int depth, int alpha, int beta, int ply);
  int qsearch(int alpha, int beta, int ply);
  bool is_repetition() const;
  void score_moves(const MoveList& l, int* scores, int ply, Move pv_move) const;
  int cont_score(int ply, int piece, int to) const;
  int correction(int ply) const;
  void update_correction(int ply, int diff, int depth);
  void update_cont(int ply, int piece, int to, int bonus);
  void check_limits();
  std::int64_t elapsed_ms() const;
  std::uint64_t nps() const;

  Position pos_;
  std::vector<U64> keys_;  // game history + search path, including the current position
  int root_index_ = 0;     // index of the root position in keys_
  Limits limits_;
  std::atomic<std::int64_t> start_ms_{0};  // steady-clock ms; reset on ponderhit
  std::chrono::steady_clock::time_point start_tp_;
  std::int64_t soft_ms_ = -1, hard_ms_ = -1;
  std::uint64_t nodes_ = 0;
  int seldepth_ = 0;
  Move pv_[MAX_PLY + 1][MAX_PLY + 1];
  int pv_len_[MAX_PLY + 1] = {};
  Move killers_[MAX_PLY + 1][2];
  int history_[2][64][64] = {};
  std::vector<std::int16_t> cont_ = std::vector<std::int16_t>(2 * 12 * 64 * 12 * 64, 0);  // [table][prev piece][prev to][piece][to]
  std::int16_t corr_pawn_[2][CORR_SIZE] = {};
  std::int16_t corr_nonpawn_[2][2][CORR_SIZE] = {};  // [side to move][colour of the pieces]
  std::int16_t corr_cont_[12][64] = {};
  int stack_piece_[MAX_PLY + 2] = {};  // piece moved to reach each ply (NO_PIECE: root / null move)
  int stack_to_[MAX_PLY + 2] = {};
  int stack_eval_[MAX_PLY + 2] = {};   // static evaluation per ply (-VALUE_INF in check)
  Move root_pv_move_;
  bool after_null_[MAX_PLY + 2] = {};  // node was reached by a null move
  bool first_iteration_done_ = false;  // node limits apply only after the depth-1 iteration has completed
  int lmr_[64][64] = {};
  int nmp_min_ply_ = 0;                // null moves disabled below this ply (verification)
};

std::string format_score(int score);  // "cp 23" or "mate -3"
}  // namespace bt

