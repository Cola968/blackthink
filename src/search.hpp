#pragma once
#include <atomic>
#include <chrono>
#include <cstdint>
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
constexpr int VALUE_MATE_BOUND = VALUE_MATE - 2 * MAX_PLY;  // |score| >= this means forced mate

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

// Tunable search constants: X(name, default, min, max). Margins are centipawns, reductions 1/1024 ply.
#define BT_SEARCH_PARAMS(X)                                                                                        \
  X(RfpDepth, 9, 1, 16) X(RfpMargin, 72, 20, 200) X(RfpImproving, 55, 0, 200) X(RfpWorse, 15, 0, 100)              \
  X(RazorBase, 220, 0, 800) X(RazorMul, 120, 0, 500)                                                               \
  X(NmpBase, 4, 1, 8) X(NmpDiv, 4, 1, 12) X(NmpEval, 180, 40, 600) X(NmpMargin, 120, -100, 400) X(NmpDepthMul, 12, 0, 40) \
  X(PcMargin, 170, 40, 500) X(PcImproving, 45, 0, 200)                                                             \
  X(LmpBase, 3, 1, 12) X(LmpMul, 100, 30, 250)                                                                     \
  X(FutBase, 90, 0, 400) X(FutMul, 85, 20, 250) X(FutDepth, 10, 2, 16) X(FutHist, 60, 0, 300)                      \
  X(CaptFutBase, 180, 0, 600) X(CaptFutMul, 160, 30, 500)                                                          \
  X(SeeQuiet, 22, 5, 80) X(SeeCapt, 90, 20, 250) X(HistPruneMul, 3600, 500, 12000)                                 \
  X(SeDepth, 7, 4, 12) X(SeMargin, 100, 20, 300) X(SeDouble, 14, 0, 80) X(SeTriple, 70, 20, 300)                   \
  X(LmrBase, 800, 0, 2500) X(LmrMul, 430, 150, 900) X(LmrCaptBase, 200, 0, 2500) X(LmrCaptMul, 350, 100, 900)      \
  X(LmrPv, 1000, 0, 3000) X(LmrTtPv, 800, 0, 3000) X(LmrCut, 1500, 0, 4000) X(LmrImproving, 500, 0, 2500)          \
  X(LmrTtCapt, 800, 0, 3000) X(LmrCutoffs, 800, 0, 3000) X(LmrCheck, 800, 0, 3000) X(LmrKiller, 800, 0, 3000)      \
  X(LmrHist, 9000, 3000, 40000) X(LmrCaptHist, 9000, 3000, 40000) X(LmrDeeper, 40, 5, 200) X(LmrShallower, 8, 0, 60) \
  X(BonusMul, 170, 40, 500) X(BonusSub, 60, 0, 600) X(BonusMax, 1700, 400, 5000)                                   \
  X(MalusMul, 200, 40, 600) X(MalusSub, 60, 0, 600) X(MalusMax, 1500, 400, 5000)                                   \
  X(EvalHist, 6, 0, 30) X(CorrPawn, 12, 0, 40) X(CorrNonPawn, 10, 0, 40) X(CorrMinor, 7, 0, 40) X(CorrCont, 10, 0, 40) \
  X(LowPly, 0, 0, 24) X(LmrCorr, 0, 0, 60) X(NmpCut, 0, 0, 1) X(TtCutNode, 0, 0, 1) X(LmrAll, 0, 0, 1)                \
  X(QsFut, 130, 0, 500) X(QsSee, 20, 0, 200) X(AspDelta, 11, 4, 60)                                                \
  X(TmDiv, 22, 8, 60) X(TmInc, 75, 20, 100) X(TmMax, 450, 150, 1000) X(TmNode, 150, 100, 250) X(TmNodeMul, 110, 0, 200) X(TmStable, 100, 0, 200)

struct SearchParams {
#define X(n, d, lo, hi) int n = d;
  BT_SEARCH_PARAMS(X)
#undef X
};

constexpr int CORR_SIZE = 16384;     // entries per correction-history table and side
constexpr int PAWN_HIST_SIZE = 512;  // pawn-structure buckets of the pawn history

class Search {
 public:
  explicit Search(std::size_t hash_mb = TranspositionTable::DEFAULT_MB);
  SearchParams params;
  void apply_params();  // rebuilds the reduction tables; call after changing `params` (between searches only)
  using InfoFn = std::function<void(const std::string&)>;

  // history: Zobrist keys of all game positions *before* `pos` (oldest first); used for repetition detection. `info` receives UCI "info ..."
  // lines; may be empty.
  SearchResult run(const Position& pos, const std::vector<U64>& history, const Limits& limits, InfoFn info = {}, bool clock_prepared = false);

  std::atomic<bool> stop{false};       // set to abort as soon as possible
  std::atomic<bool> pondering{false};  // while true, the clock is not enforced
  void prepare_clock(bool ponder);     // set before starting an asynchronous UCI search
  void ponderhit();                    // switch from pondering to normal timed search

  void clear();  // resets heuristics and the transposition table (ucinewgame); a helper keeps the shared table untouched
  // Lazy SMP helper (id >= 1): searches through a table shared with the main search and prints nothing; id 0 = main search.
  void set_helper(int id) { helper_id_ = id; }
  TranspositionTable tt;
  Evaluator ev_;  // classical by default; a loaded network switches to NNUE. Only between searches.

 private:
  friend class MovePicker;
  using ContRow = std::int16_t[64];  // [to] of one moving piece
  struct Stack {
    Move move, excluded, killer;
    int piece = NO_PIECE, eval = 0, corr = 0, reduction = 0, cutoffs = 0;
    std::int16_t (*cont)[64] = nullptr;  // continuation history rows [piece][to] selected by the move made at this node
    bool in_check = false, tt_pv = false, tt_hit = false;
    U64 threats = 0;  // squares attacked by the opponent
  };
  template <bool PV> int search(int depth, int alpha, int beta, int ply, bool cutnode);
  template <bool PV> int qsearch(int alpha, int beta, int ply);
  bool is_repetition(int ply) const;
  int evaluate_corrected(int raw, int ply);
  void update_correction(int ply, int diff, int depth);
  int draw_score() const { return 0; }
  int quiet_history(const Stack* ss, Move m) const;
  std::int16_t& main_history(const Stack* ss, Move m) {
    return history_[pos_.side][(ss->threats >> m.from()) & 1][(ss->threats >> m.to()) & 1][m.v & 4095];
  }
  std::int16_t& capture_history(Move m) { return capt_hist_[pos_.piece_on(m.from())][m.to()][m.flags() == EP_CAPTURE || !m.is_capture() ? PAWN : type_of(pos_.piece_on(m.to()))]; }
  std::int16_t* pawn_history(int piece) { return pawn_hist_.data() + ((pos_.pawn_key() & (PAWN_HIST_SIZE - 1)) * 12 + std::size_t(piece)) * 64; }
  void update_cont(Stack* ss, int piece, int to, int bonus);
  void update_quiet(Stack* ss, Move m, int bonus);
  void make(Stack* ss, Move m, Undo& u);
  void unmake(Move m, const Undo& u);
  void check_limits();
  std::int64_t elapsed_ms() const;
  std::uint64_t nps() const;

  Position pos_;
  std::vector<U64> keys_;  // game history + search path, including the current position
  Limits limits_;
  std::atomic<std::int64_t> start_ms_{0};  // steady-clock ms; reset on ponderhit
  std::chrono::steady_clock::time_point start_tp_;
  std::int64_t soft_ms_ = -1, hard_ms_ = -1;
  unsigned clock_check_mask_ = 1023;
  std::uint64_t nodes_ = 0;
  int seldepth_ = 0, root_depth_ = 0, nmp_min_ply_ = 0;
  bool first_iteration_done_ = false;  // node limits apply only after the depth-1 iteration has completed
  int helper_id_ = 0;
  Move pv_[MAX_PLY + 2][MAX_PLY + 2];
  int pv_len_[MAX_PLY + 2] = {};
  Move root_pv_move_;
  std::uint64_t root_nodes_[65536 / 16] = {};  // per from/to
  Stack stack_storage_[MAX_PLY + 12];
  Stack* const stack_ = stack_storage_ + 8;

  std::int16_t history_[2][2][2][4096] = {};  // [side][from attacked][to attacked][from, to]
  std::int16_t capt_hist_[12][64][6] = {};
  std::int16_t low_ply_[4][4096] = {};  // quiet moves near the root, cleared before every search
  std::vector<std::int16_t> pawn_hist_;  // [pawn bucket][piece][to]
  std::vector<std::int16_t> cont_;       // [previous piece (12 = none)][previous to][piece][to]
  std::int16_t corr_pawn_[2][CORR_SIZE] = {}, corr_minor_[2][CORR_SIZE] = {}, corr_nonpawn_[2][2][CORR_SIZE] = {};
  std::int16_t corr_cont_[2][13 * 64][64 * 12] = {};
  int red_quiet_[256] = {}, red_capt_[256] = {};
};

std::string format_score(int score);  // "cp 23" or "mate -3"
}  // namespace bt
