#pragma once
#include <atomic>
#include <chrono>
#include <cstdint>
#include <functional>
#include <string>
#include <utility>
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
  std::uint64_t staged_quiet_scores_avoided = 0;  // populated only with StagedPicker=1
  std::uint64_t staged_picker_comparisons_avoided = 0;  // baseline full-list selection comparisons avoided
};

// Search constants that experiment S (docs/V0.5/STRENGTH-PLAN.md) varies.
// The frozen N5 defaults have a deterministic classical bench-5 signature of 34018 nodes.
constexpr int CORR_SIZE = 16384;  // entries per correction-history table

namespace detail {
// Capture History is a secondary ordering signal; bad-capture placement remains a distinct stage.
// Runtime callers pass the bounded history value divided by eight.
constexpr int capture_order_score(int mvv_score, int history_bonus, bool losing_see, int bad_order) noexcept {
  const int stage = losing_see && bad_order == 1 ? (1 << 21)
                  : losing_see && bad_order >= 2 ? -(1 << 20)
                  : (1 << 24);
  return stage + mvv_score + history_bonus;
}
// Applied after both integer and fractional LMR calculations and all modifiers.
constexpr bool staged_priority(Move m, Move first, Move killer0, Move killer1) noexcept {
  // Classification is based on immutable node-entry values; live killer updates may occur in singular verification.
  return m == first || m.is_capture() || m.is_promo() || m == killer0 || m == killer1;
}
constexpr bool staged_prefix_strictly_dominates(int prefix_min, int tail_max) noexcept {
  // Strict comparison preserves eager swap-selection's first-seen tie order.
  return prefix_min > tail_max;
}
template <typename Item, typename IsPriority>
inline void pick_staged_prefix(Item* items, int* scores, int size, int first,
                               IsPriority is_priority) {
  int best = -1;
  for (int j = first; j < size; ++j) {
    if (!is_priority(items[j])) continue;
    if (best < 0 || scores[j] > scores[best]) best = j;
  }
  if (best >= 0) {
    std::swap(items[first], items[best]);
    std::swap(scores[first], scores[best]);
  }
}
constexpr int diagnostic_lmr_reduction(int reduction, bool no_lmr) noexcept {
  return no_lmr ? 0 : reduction;
}
constexpr int finalize_lmr_reduction(int reduction, bool threat_lmr, bool threat_move,
                                        bool guard_root_lmr, bool is_root, bool no_lmr) noexcept {
  if (threat_lmr && threat_move && reduction >= 2) --reduction;
  if (guard_root_lmr && is_root && reduction > 1) reduction = 1;
  return diagnostic_lmr_reduction(reduction, no_lmr);
}
constexpr bool correction_exclusion_allows_update(bool has_excl, bool excluded_line, bool corr_excl) noexcept {
  return !has_excl && !(corr_excl && excluded_line);
}
constexpr int bounded_history_update(int current, int bonus, int limit) noexcept {
  const int magnitude = bonus < 0 ? -bonus : bonus;
  const int next = current + bonus - current * magnitude / limit;
  return next > limit ? limit : next < -limit ? -limit : next;
}
constexpr bool probcut_tt_suppresses(bool hit, int entry_depth, int depth, Bound bound,
                                     int tt_score, int pc_beta) noexcept {
  // A low exact/upper value rules out this fail-high. A low lower bound does not.
  return hit && entry_depth >= depth - 3 &&
         (bound == BOUND_EXACT || bound == BOUND_UPPER) && tt_score < pc_beta;
}
constexpr std::size_t ROOT_EFFORT_BASE = 64 * 64;
constexpr std::size_t ROOT_EFFORT_SIZE = ROOT_EFFORT_BASE + 2 * 8 * 3 * 4;
// Normal move slot plus an exact per-color/file/destination-file-delta/promotion slot.
constexpr std::size_t root_effort_index(Move m) noexcept {
  const std::size_t from_to = std::size_t(m.from()) * 64 + std::size_t(m.to());
  if (!m.is_promo()) return from_to;
  const int rank = m.from() / 8;
  const int file_delta = (m.to() % 8) - (m.from() % 8);
  if ((rank != 1 && rank != 6) || file_delta < -1 || file_delta > 1) return from_to;
  const std::size_t side = rank == 6 ? 0 : 1;
  const std::size_t file = std::size_t(m.from() % 8);
  const std::size_t lane = std::size_t(file_delta + 1);
  const std::size_t promo = std::size_t(int(m.promo_type()) - int(KNIGHT));
  return ROOT_EFFORT_BASE + (((side * 8 + file) * 3 + lane) * 4 + promo);
}
}  // namespace detail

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
  int corr_hist_mode = 0;  // 0=legacy all sources, 1=pawn-only, 2=non-pawn-only, 3=continuation-only; active only with CorrHist=1
  int low_ply_hist = 0;    // add and update a compact ply-0/1 quiet history, default off
  int pawn_hist = 0;       // pawn-structure-conditioned quiet history, default off
  int pawn_hist_weight = 1;  // additive weight / 4 (range 0..4), used only when PawnHist=1
  static constexpr int lazy_legal = 0;    // generate pseudo-legal moves and check legality only for moves about to be searched (staged: skips make/unmake of moves a cutoff never reaches)
  // N6 search candidates (all default 0 = bit-identical RC1 behaviour; each is a separate one-factor ablation):
  int lite_legal = 0;    // skip the redundant has_legal_move() call on hash cutoffs and on the reverse-futility return (nodes where a legal move is implied)
  int nmp_eval_r = 0;    // >0: null-move reduction grows by (static_eval - beta) / nmp_eval_r plies (max +3)
  int fut_lmr = 0;       // 1: quiet futility uses the LMR-reduced depth (depth - lmr_[depth][i], >=1) instead of the raw depth
  int rfp_improving = 0; // 1: reverse futility margin uses depth-1 when the node is improving
  int tt_eval = 0;       // 1: a non-mate hash score with a bound pointing beyond the static eval replaces it for pruning decisions (TT layout unchanged, score only)
  int improving_fallback = 0; // 1: improving compares with the node four plies back when the node two plies back was in check
  int qstale_lazy = 0;  // 1: quiescence skips the per-node stalemate probe while the side to move still has non-pawn material
  int tm_stop_pct = 50;  // TMStopPct: an iteration is not started once elapsed >= soft * pct/100 * scale (50 = RC1 behaviour, i.e. half of the soft budget)
  int tm_mtg = 30;       // TMMtg: assumed moves to go without movestogo (30 = RC1)
  int node_tm = 0;       // node-based time management: scale the soft time limit by the best move's root node share and its stability
  int staged_picker = 0; // eagerly scores at node entry; stages selection to avoid scanning quiet tail before higher score bands; default off
  int corr_excl = 0;     // do not learn corrections from singular-exclusion searches (their best move is biased)
  int corr_minor = 0;    // extra correction table keyed by the minor pieces (knights, bishops) of both sides
  int corr_major = 0;    // extra correction table keyed by the major pieces (rooks, queens, kings) of both sides
  int corr_cont2 = 0;    // continuation correction on the pair of the last two moves (not only the last one)
  int cont4 = 0;         // optional 4-ply continuation-history source, default off; requires ContHist
  int qdelta = 0;        // quiescence delta pruning (captures that cannot reach alpha even with margin), off in endgames
  int qdelta_margin = 200;
  int hist_prune = 0;    // prune late quiet non-killers whose (butterfly + continuation) history is very negative at low depth
  int hist_prune_margin = 2500;
  // Diagnostics for fault isolation (blunder audit); all 0 = normal search, tree identical.
  int diag_no_nmp = 0, diag_no_lmr = 0, diag_no_ttcut = 0;
  int diag_root_trace = 0;  // emit bounded root-move ordering/search effort records through UCI info string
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
  int guard_root_lmr = 0;      // cap root quiet reductions at one ply (package anti-blunder), default off
  int razor = 0;         // razoring: depth <= 2, static eval + razor_margin * depth <= alpha -> verify with a quiescence search
  int razor_margin = 250;
  // Experiment S4 (docs/V0.5/N3-SEARCH.md): singular extensions and ProbCut. Both off = V0.4 search.
  int singular = 1;      // singular extension: hash move much better than all alternatives (verified with an excluded-move search at reduced depth) -> +1 ply; multi-cut if the alternatives already beat beta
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
  static constexpr int post_lmr = 0;     // 0 baseline, 1 deeper confirmation, 2 shallower trial (separate arms)
  int lmr_cut = 0;       // one ply more LMR in expected cut nodes (non-PV, parity of the null-window chain)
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
                   InfoFn info = {}, bool clock_prepared = false);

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
  friend struct SearchTestAccess;
  int negamax(int depth, int alpha, int beta, int ply, int known_check = -1, bool excluded_line = false);
  int qsearch(int alpha, int beta, int ply, int known_check = -1);
  bool is_repetition() const;
  bool addresses_threat(Move m, int ply) const;  // quiet move evades / blocks / newly defends the confirmed threat of this ply
  bool gives_check(Move m) const;  // exact: plays the move on a copy (only used when a pruning rule would skip the move)
  void score_moves(const MoveList& l, int* scores, int ply, Move pv_move) const;
  int cont_score(int ply, int piece, int to) const;
  int correction(int ply) const;
  std::size_t pawn_history_base() const;
  std::size_t pawn_history_index(int piece_type, int to) const;
  void update_correction(int ply, int diff, int depth);
  void update_cont(int ply, int piece, int to, int bonus);
  void check_limits();
  std::int64_t elapsed_ms() const;
  std::uint64_t nps() const;

  InfoFn trace_info_;  // active only for a search with DiagRootTrace=1; cleared before run() returns
  std::uint32_t trace_records_ = 0;  // hard cap for opt-in root trace output per search
  Position pos_;
  std::vector<U64> keys_;  // game history + search path, including the current position
  int root_index_ = 0;     // index of the root position in keys_
  Limits limits_;
  std::atomic<std::int64_t> start_ms_{0};  // steady-clock ms; reset on ponderhit
  std::chrono::steady_clock::time_point start_tp_;
  std::int64_t soft_ms_ = -1, hard_ms_ = -1;
  unsigned clock_check_mask_ = 1023;  // tightened for very short clock budgets
  std::uint64_t nodes_ = 0;
  std::uint64_t staged_quiet_scores_deferred_ = 0, staged_quiet_scores_materialized_ = 0;
  std::uint64_t staged_picker_comparisons_avoided_ = 0;
  std::uint64_t singular_verifications_ = 0, singular_killer_mutations_ = 0;
  int seldepth_ = 0;
  Move pv_[MAX_PLY + 1][MAX_PLY + 1];
  int pv_len_[MAX_PLY + 1] = {};
  Move killers_[MAX_PLY + 1][2];
  int history_[2][64][64] = {};
  std::vector<std::int16_t> low_ply_history_;  // allocated only when enabled; [ply 0/1][side][from][to], 32 KiB per Search
  std::vector<std::int16_t> pawn_history_;  // allocated only when enabled; [side][256 pawn buckets][piece type][to], 384 KiB/Search
  std::vector<std::int16_t> cont_;  // [table][prev piece][prev to][piece][to]
  std::int16_t corr_pawn_[2][CORR_SIZE] = {};
  std::int16_t corr_nonpawn_[2][2][CORR_SIZE] = {};  // [side to move][colour of the pieces]
  std::int16_t corr_cont_[12][64] = {};
  std::int16_t corr_minor_[2][CORR_SIZE] = {};
  std::int16_t corr_major_[2][CORR_SIZE] = {};
  std::vector<std::int16_t> corr_cont2_;  // allocated only when CorrCont2 is active in legacy CorrHist mode
  int stack_piece_[MAX_PLY + 2] = {};  // piece moved to reach each ply (NO_PIECE: root / null move)
  int stack_to_[MAX_PLY + 2] = {};
  bool cutnode_[MAX_PLY + 2] = {};     // expected cut node (parity of the null-window chain; false at the root and in PV nodes)
  int capt_hist_[12][64][6] = {};      // [moving piece][to][victim type]
  Move excluded_[MAX_PLY + 2];         // move excluded at this ply (singular-extension verification search)
  int stack_eval_[MAX_PLY + 2] = {};   // static evaluation per ply (-VALUE_INF in check)
  Move root_pv_move_;
  std::uint64_t root_move_nodes_[detail::ROOT_EFFORT_SIZE] = {};  // exact move key, including promotion kind
  Move prev_best_;
  int stable_iters_ = 0;
  int threat_from_[MAX_PLY + 2] = {}, threat_to_[MAX_PLY + 2] = {};  // confirmed null-move threat at this ply (to = -1: none)
  bool after_null_[MAX_PLY + 2] = {};  // node was reached by a null move
  bool first_iteration_done_ = false;  // node limits apply only after the depth-1 iteration has completed
  int lmr_[64][64] = {};
  int lmr16_[64][64] = {};            // fractional table, 1/16 ply
  int prior_red_[MAX_PLY + 2] = {};  // reduction (plies) the parent applied to the move leading to this ply
  int nmp_min_ply_ = 0;                // null moves disabled below this ply (verification)
  int helper_id_ = 0;                  // 0 = main search thread
};

std::string format_score(int score);  // "cp 23" or "mate -3"
}  // namespace bt

