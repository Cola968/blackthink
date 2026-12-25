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

// Search constants that experiment S (docs/V0.5/STRENGTH-PLAN.md) varies.
// The frozen N5 defaults have a deterministic classical bench-5 signature of 34018 nodes.
constexpr int CORR_SIZE = 16384;  // entries per correction-history table
constexpr int LMR_CUTOFF_LIMIT = 3;  // LmrCutoffCnt: child-ply cutoffs tolerated before the extra reduction

struct SearchParams {
  int rfp_margin = 80, rfp_max_depth = 6;  // reverse futility: static_eval - margin*depth >= beta, depth <= max
  int nmp_base = 3, nmp_div = 6, nmp_min_depth = 3;  // null move: R = base + depth/div, from depth min
  int lmr_base = 75, lmr_div = 225;        // LMR reduction = base/100 + ln(depth)*ln(move)/(div/100)
  int asp_delta = 25;                      // aspiration window half width
  // Experiment S2 (re-test of the V0.4 techniques under NNUE, docs/V0.5/STRENGTH-PLAN.md): all off = the accepted V0.4 search.
  int hist_gravity = 1;  // history with gravity + malus for quiets tried before a cutoff (V0.4 `hist`)
  int cont_hist = 0;     // continuation history (1 and 2 plies back) in ordering (V0.4 `cont`; needs hist_gravity)
  int lmr_hist = 0;      // history-dependent LMR (V0.4 `lmrh`; needs hist_gravity)
  int corr_hist = 0;     // correction history of the static evaluation used for pruning decisions (V0.4 `corr`)
  static constexpr int lazy_legal = 0;    // generate pseudo-legal moves and check legality only for moves about to be searched (staged: skips make/unmake of moves a cutoff never reaches)
  int node_tm = 0;       // node-based time management: scale the soft time limit by the best move's root node share and its stability
  int corr_excl = 0;     // do not learn corrections from singular-exclusion searches (their best move is biased)
  int corr_minor = 0;    // extra correction table keyed by the minor pieces (knights, bishops) of both sides
  int corr_major = 0;    // extra correction table keyed by the major pieces (rooks, queens, kings) of both sides
  int corr_cont2 = 0;    // continuation correction on the pair of the last two moves (not only the last one)
  int cont4 = 0;         // continuation history also on the move four plies back
  int cont_skip_null = 0, counter_move = 0; // N6: don't bridge null moves; counter-move ordering
  int corr_keys_v2 = 0, corr_bound_safe = 0, corr_qsearch = 0;
  int corr_limit = 64; // int16 fixed-point range: 1..127 cp
  int qdelta = 0;        // quiescence delta pruning (captures that cannot reach alpha even with margin), off in endgames
  int qdelta_margin = 200;
  int hist_prune = 0;    // prune late quiet non-killers whose (butterfly + continuation) history is very negative at low depth
  int hist_prune_margin = 2500;
  // Diagnostics for fault isolation (blunder audit); all 0 = normal search, tree identical.
  int diag_no_nmp = 0, diag_no_lmr = 0, diag_no_ttcut = 0;
  int lmr_adapt = 0;     // adaptive LMR: one ply more when the static evaluation is not improving, one less when it is
  // Experiment S3 (N3 re-test, docs/V0.5/N3-SEARCH.md): pruning/reduction techniques the V0.4 search does not have. All off = the V0.4 search (bench unchanged).
  int iir = 0;           // internal iterative reduction: one ply less at depth >= 4 when there is no hash move
  int lmp = 0;           // late move pruning: skip late quiet moves at shallow depth in non-PV nodes (count 3 + depth^2, halved when not improving)
  // TM07 (N5.1): dynamic time management. From depth 5, a completed iteration may extend the soft limit (never the hard limit, never a mate score):
  // score drop >= 40 cp (x1.25, >= 100 cp x1.5), changed root best move (x1.2; x1.1 if it changed one iteration earlier), aspiration fail-low in this iteration (x1.15), capped at x1.8.
  int tm07 = 0;
  int futility = 1;      // futility pruning: skip quiet moves when static eval + fut_margin * depth <= alpha (depth <= 6, non-PV, not in check)
  int fut_margin = 110;
  int see_prune = 1;     // skip moves with a clearly losing static exchange at shallow depth (quiets -see_q*depth, captures -see_c*depth)
  int see_q = 60, see_c = 100;
  int guard_king_pressure = 0; // 0 off, 1 binary, 2 graded: protect search near an attacked king; experimental
  // Threat awareness (N5.1): a confirmed threat = the capture found by the opponent after a FAILED null move (SEE-winning). ThreatFutility: such a threat-addressing quiet move
  // (evades, blocks, or newly defends the threatened square) is not futility-pruned; ThreatLMR: its reduction is one ply smaller (only when r >= 2); ThreatOrdering: +bonus in move ordering. Separate switches.
  int threat_futility = 0, threat_lmr = 0, threat_ordering = 0;
  int threat_tt_validate = 0, threat_live_cutoff = 0; // N6 TH04/TH05: independently testable; both default off
  int threat_safe_escape = 0, threat_defender_see = 0; // TH06/TH07: safer evasion / exchange-tested extra defenders
  int threat_severity_lmr = 0, threat_see = 0; // TH08/TH09: limited reduction / SEE relief
  int guard_root_lmr = 0;      // cap root quiet reductions at one ply (package anti-blunder), default off
  int razor = 0;         // razoring: depth <= 2, static eval + razor_margin * depth <= alpha -> verify with a quiescence search
  int razor_margin = 250;
  // Experiment S4 (docs/V0.5/N3-SEARCH.md): singular extensions and ProbCut. Both off = V0.4 search.
  int singular = 0;      // singular extension: hash move much better than all alternatives (verified with an excluded-move search at reduced depth) -> +1 ply; multi-cut if the alternatives already beat beta
  int singular_double = 0, singular_pv_safe = 0; // independent N6 candidates
  int se_depth = 8;      // minimum depth
  int se_margin = 2;     // singular beta = hash score - se_margin * depth
  int probcut = 0;       // ProbCut: in non-PV nodes a capture that wins by pc_margin in qsearch and in a reduced search is assumed to cut
  int pc_margin = 200;
  // Experiment S5: capture history in capture ordering/malus, and cut-node aware LMR.
  int bad_capt_order = 0;  // 1: captures with negative SEE are tried after the killer moves (before quiets); 2: after the quiet moves
  int capt_hist = 0;     // history[piece][to][victim] added to the MVV-LVA capture score; bonus for a cutting capture, malus for captures tried before it
  int lmr_frac = 0;      // fractional LMR: reductions kept in 1/16 ply (table not truncated, adjustments continuous), rounded once at the end
  static constexpr int hindsight = 0;     // hindsight depth adjustment: a node reached by a reduction >= 2 whose static evaluation plus the parent's exceeds hind_margin (the move lost ground for its mover) is searched one ply shallower
  int hind_margin = 180;
  int post_lmr = 0;     // 0 baseline, 1 deeper confirmation, 2 shallower trial (separate arms)
  int lmr_cut = 0;       // one ply more LMR in expected cut nodes (non-PV, parity of the null-window chain)
  int lmr_cutoff_cnt = 0;  // one ply more LMR when the child ply already produced more than LMR_CUTOFF_LIMIT searched beta cutoffs
};

class Search {
 public:
  explicit Search(std::size_t hash_mb = TranspositionTable::DEFAULT_MB) : tt(hash_mb) { apply_params(); }
  SearchParams params;
  void apply_params();  // rebuilds the LMR table; call after changing `params` (between searches only)
  using InfoFn = std::function<void(const std::string&)>;
  // Optional data-generation observer; invoked only on completed root iterations.
  // Return true to keep that completed result and finish the search.
  using IterationFn = std::function<bool(const SearchResult&, std::uint64_t, bool)>;

  // history: Zobrist keys of all game positions *before* `pos` (oldest first); used for
  // repetition detection. `info` receives UCI "info ..." lines; may be empty.
  SearchResult run(const Position& pos, const std::vector<U64>& history, const Limits& limits,
                   InfoFn info = {}, bool clock_prepared = false, IterationFn iteration = {});

  std::atomic<bool> stop{false};     // set to abort as soon as possible
  std::atomic<bool> pondering{false};  // while true, the clock is not enforced
  void prepare_clock(bool ponder);  // set before starting an asynchronous UCI search
  void ponderhit();                    // switch from pondering to normal timed search

  // Resets heuristics and the transposition table between games (ucinewgame). A Lazy SMP helper keeps the shared table untouched.
  void clear();
  // Lazy SMP helper (id >= 1): searches through a table shared with the main search, prints nothing, never advances the table generation and
  // skips iterations in the staggered pattern of the standard Lazy SMP scheme; id 0 = main search.
  void set_helper(int id) { helper_id_ = id; }
  TranspositionTable tt;
  // Evaluation: classical by default; a loaded network switches to NNUE. Only between searches.
  Evaluator ev_;

 private:
  enum class CutoffSource : std::uint8_t { None, SearchedMove, TranspositionTable };
  struct CutoffEvidence {
    Move move{};
    CutoffSource source = CutoffSource::None;
    TTEntry tt_entry{}; // actual entry read at cutoff, not a second shared-TT probe
  };
  int negamax(int depth, int alpha, int beta, int ply, int known_check = -1,
              CutoffEvidence* evidence = nullptr);
  int qsearch(int alpha, int beta, int ply, int known_check = -1,
              CutoffEvidence* evidence = nullptr);
  Move validated_tt_threat(int min_depth, int child_beta, int child_ply) const;
  bool is_repetition() const;
  int threat_lmr_relief(Move capture, CutoffSource source) const;
  int threat_see_threshold(int depth, bool quiet, bool threat_move) const;
  bool addresses_threat(Move m, int ply) const;  // quiet move evades / blocks / newly defends the confirmed threat of this ply
  bool gives_check(Move m) const;  // exact: plays the move on a copy (only used when a pruning rule would skip the move)
  void score_moves(const MoveList& l, int* scores, int ply, Move pv_move) const;
  int cont_score(int ply, int piece, int to) const;
  int correction_minor_index() const;
  struct CorrectionKeys { int pawn, white, black, minor, major; };
  CorrectionKeys correction_keys() const;
  int correction(int ply) const;
  int correction(int ply, const CorrectionKeys& keys) const;
  bool informative_correction_bound(Bound bound, int best, int raw, int corrected) const;
  int singular_extension(int score, int threshold, int depth, int ply, bool pv_node) const;
  void update_correction(int ply, int diff, int depth);
  void update_correction(int ply, int diff, int depth, const CorrectionKeys& keys);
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
  unsigned clock_check_mask_ = 1023;  // tightened for very short clock budgets
  std::uint64_t nodes_ = 0;
  int seldepth_ = 0;
  Move pv_[MAX_PLY + 1][MAX_PLY + 1];
  int pv_len_[MAX_PLY + 1] = {};
  Move killers_[MAX_PLY + 1][2];
  Move counters_[12][64]{}; // response to preceding move, per search worker
  int history_[2][64][64] = {};
  std::vector<std::int16_t> cont_;  // [table][prev piece][prev to][piece][to]
  std::int16_t corr_pawn_[2][CORR_SIZE] = {};
  std::int16_t corr_nonpawn_[2][2][CORR_SIZE] = {};  // [side to move][colour of the pieces]
  std::int16_t corr_cont_[12][64] = {};
  std::int16_t corr_minor_[2][CORR_SIZE] = {};
  std::int16_t corr_major_[2][CORR_SIZE] = {};
  std::vector<std::int16_t> corr_cont2_; // allocate only when active
  int stack_piece_[MAX_PLY + 2] = {};  // piece moved to reach each ply (NO_PIECE: root / null move)
  int stack_to_[MAX_PLY + 2] = {};
  bool cutnode_[MAX_PLY + 2] = {};     // expected cut node (parity of the null-window chain; false at the root and in PV nodes)
  int capt_hist_[12][64][6] = {};      // [moving piece][to][victim type]
  Move excluded_[MAX_PLY + 2];         // move excluded at this ply (singular-extension verification search)
  int stack_eval_[MAX_PLY + 2] = {};   // static evaluation per ply (-VALUE_INF in check)
  Move root_pv_move_;
  std::uint64_t root_move_nodes_[64 * 64] = {};  // nodes spent below each root move in the current iteration
  Move prev_best_;
  int stable_iters_ = 0;
  int threat_from_[MAX_PLY + 2] = {}, threat_to_[MAX_PLY + 2] = {};  // confirmed null-move threat at this ply (to = -1: none)
  bool after_null_[MAX_PLY + 2] = {};  // node was reached by a null move
  bool first_iteration_done_ = false;  // node limits apply only after the depth-1 iteration has completed
  int lmr_[64][64] = {};
  int lmr16_[64][64] = {};            // fractional table, 1/16 ply
  int prior_red_[MAX_PLY + 2] = {};  // reduction (plies) the parent applied to the move leading to this ply
  // LmrCutoffCnt: searched beta cutoffs per ply. A node at ply p clears slot p + 2 on entry, so while its parent's
  // later siblings are searched, slot p + 1 keeps collecting the cutoffs of the nodes below them. Untouched when off.
  int cutoff_cnt_[MAX_PLY + 3] = {};
  int nmp_min_ply_ = 0;                // null moves disabled below this ply (verification)
  int applied_corr_keys_v2_ = 0; // clear only affected history when changing key schema
  int double_extensions_ = 0; // active double extensions on this recursive path
  int helper_id_ = 0;                  // 0 = main search thread
};

std::string format_score(int score);  // "cp 23" or "mate -3"
}  // namespace bt

