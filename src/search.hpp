#pragma once
#include <atomic>
#include <chrono>
#include <functional>
#include <string>
#include <vector>
#include "movegen.hpp"
#include "tt.hpp"

namespace bt {
constexpr int MAX_PLY = 128;
constexpr int VALUE_INF = 32001;
constexpr int VALUE_MATE = 32000;
constexpr int VALUE_MATE_BOUND = VALUE_MATE - MAX_PLY;  // |score| >= this means forced mate

constexpr int CORR_SIZE = 16384;  // entries per correction-history table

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

class Search {
 public:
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

 private:
  int negamax(int depth, int alpha, int beta, int ply);
  int qsearch(int alpha, int beta, int ply);
  bool is_repetition() const;
  void score_moves(const MoveList& l, int* scores, int ply, Move pv_move, bool use_cont = false) const;
  int cont_score(int ply, int piece, int to) const;
  int capture_victim(Move m) const;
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
  // Continuation history: how well a (piece, to) quiet move has worked as the reply to the move
  // made 1 ply (index 0) and 2 plies (index 1) earlier. [prev piece][prev to][piece][to]
  std::vector<std::int16_t> cont_ = std::vector<std::int16_t>(2 * 12 * 64 * 12 * 64, 0);
  // Correction history: learned corrections of the static evaluation, indexed by pawn structure,
  // by each side's non-pawn piece placement and by the previous move. Entries are in 1/256 cp.
  std::int16_t corr_pawn_[2][CORR_SIZE] = {};
  std::int16_t corr_nonpawn_[2][2][CORR_SIZE] = {};  // [side to move][colour of the pieces]
  std::int16_t corr_cont_[12][64] = {};
  std::int16_t cap_hist_[12][64][6] = {};  // capture history: [piece][to][captured type]
  Move counter_[12][64];                   // counter moves: reply that refuted the previous move [piece][to]
  Move excluded_[MAX_PLY + 2];         // move skipped at this ply by a singular-extension search
  int stack_piece_[MAX_PLY + 2] = {};  // piece moved to reach each ply (NO_PIECE: root / null move)
  int stack_to_[MAX_PLY + 2] = {};
  Move root_pv_move_;
  bool after_null_[MAX_PLY + 2] = {};  // node was reached by a null move
  int nmp_min_ply_ = 0;                // null moves disabled below this ply (verification)
};

std::string format_score(int score);  // "cp 23" or "mate -3"
}  // namespace bt
