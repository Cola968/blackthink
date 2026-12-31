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
  std::uint64_t soft_nodes = 0;  // no further iteration once this many nodes are searched (0 = off); `nodes` stays the hard limit
  std::uint64_t cap_nodes = 0;  // hybrid limit: an iteration still running here is dropped, unless it is unstable (failed low, or a new best move without confirmation): then up to cap_nodes x cap_guard
  std::uint64_t cap_guard = 1;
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
#ifdef BT_SEARCH_STATS
  struct Iter { int depth, score; std::uint16_t best; std::uint64_t nodes, wasted; int low, high; };  // measuring build only: nodes at the end; wasted = nodes in windows that failed
  std::vector<Iter> its;
#endif
  Move best;
  Move ponder;  // second PV move, if any
  int score = 0;
  int depth = 0;
  std::uint64_t nodes = 0;
  std::vector<Move> pv;
  bool stale = false;  // the search was cut while its result was changing: `score` belongs to the last completed iteration, not to what was seen since
};

// Tunable search constants: X(name, default, min, max). Margins are centipawns, reductions 1/1024 ply.
#define BT_SEARCH_PARAMS(X)                                                                                        \
  X(RfpDepth, 8, 1, 16) X(RfpMargin, 74, 20, 200) X(RfpImproving, 56, 0, 200) X(RfpWorse, 19, 0, 100)              \
  X(RazorBase, 233, 0, 800) X(RazorMul, 168, 0, 500)                                                               \
  X(NmpBase, 4, 1, 8) X(NmpDiv, 3, 1, 12) X(NmpEval, 170, 40, 600) X(NmpMargin, 109, -100, 400) X(NmpDepthMul, 13, 0, 40) \
  X(PcMargin, 170, 40, 500) X(PcImproving, 43, 0, 200)                                                             \
  X(LmpBase, 3, 1, 12) X(LmpMul, 104, 30, 250)                                                                     \
  X(FutBase, 76, 0, 400) X(FutMul, 82, 20, 250) X(FutDepth, 10, 2, 16) X(FutHist, 72, 0, 300)                      \
  X(CaptFutBase, 170, 0, 600) X(CaptFutMul, 171, 30, 500)                                                          \
  X(SeeQuiet, 19, 5, 80) X(SeeCapt, 82, 20, 250) X(HistPruneMul, 5076, 500, 12000)                                 \
  X(SeDepth, 7, 4, 12) X(SeMargin, 100, 20, 300) X(SeDouble, 13, 0, 80) X(SeTriple, 67, 20, 300)                   \
  X(LmrBase, 773, 0, 2500) X(LmrMul, 368, 150, 900) X(LmrCaptBase, 165, 0, 2500) X(LmrCaptMul, 353, 100, 900)      \
  X(LmrPv, 1119, 0, 3000) X(LmrTtPv, 900, 0, 3000) X(LmrCut, 1598, 0, 4000) X(LmrImproving, 457, 0, 2500)          \
  X(LmrTtCapt, 867, 0, 3000) X(LmrCutoffs, 709, 0, 3000) X(LmrCheck, 877, 0, 3000) X(LmrKiller, 803, 0, 3000)      \
  X(LmrHist, 14319, 3000, 40000) X(LmrCaptHist, 8773, 3000, 40000) X(LmrDeeper, 41, 5, 200) X(LmrShallower, 9, 0, 60) \
  X(BonusMul, 174, 40, 500) X(BonusSub, 72, 0, 600) X(BonusMax, 1706, 400, 5000)                                   \
  X(MalusMul, 217, 40, 600) X(MalusSub, 36, 0, 600) X(MalusMax, 1458, 400, 5000)                                   \
  X(EvalHist, 5, 0, 30) X(CorrPawn, 12, 0, 40) X(CorrNonPawn, 10, 0, 40) X(CorrMinor, 8, 0, 40) X(CorrCont, 10, 0, 40) \
  X(LowPly, 4, 0, 24) X(LmrCorr, 11, 0, 60) X(NmpCut, 1, 0, 1) X(TtCutNode, 0, 0, 1) X(LmrAll, 1, 0, 1)                \
  X(QsFut, 213, 0, 500) X(QsSee, 14, 0, 200) X(AspDelta, 13, 4, 60)                                                \
  X(QsMoves, 3, 1, 64) X(HindDown, 1, 0, 1) X(HistFut, 1, 0, 1) X(PruneRed, 0, 0, 1) X(AlphaDec, 1, 0, 1) X(SeNeg, 3, 0, 3)             \
  X(EvalMat, 0, 0, 150) X(EvalMop, 0, 0, 30)                                                                       \
  X(TmDiv, 24, 8, 60) X(TmInc, 77, 20, 100) X(TmMax, 460, 150, 1000) X(TmNode, 149, 100, 250) X(TmNodeMul, 117, 0, 200) X(TmStable, 96, 0, 200)                          \
  X(FhKeep, 0, 0, 1) X(QsThr, 0, 0, 1) X(TmPrev, 0, 0, 300)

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
#ifdef BT_TREE_PICK
  bool tree_on = false;
  std::uint64_t tree_seen = 0, tree_rng = 88172645463325252ULL;
  Position tree_pos;
#endif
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
  int static_eval();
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
  bool unstable_ = false;  // current iteration failed low or found a new best move that is not confirmed yet
  int helper_id_ = 0;
  Move pv_[MAX_PLY + 2][MAX_PLY + 2];
  int pv_len_[MAX_PLY + 2] = {};
  Move root_pv_move_;
  int last_score_ = -VALUE_INF;  // score of the previous search of this game (option TmPrev)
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
