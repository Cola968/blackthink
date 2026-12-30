# OP3700 #20: high-clock rook-and-pawn null-move verification (preregistration only)

Status **DESIGN ONLY / NOT EXECUTED**. No engines queried, no compilation,
no new labels, no fresh positions sampled, no switch, no main/Champion
changes. Await exclusive compute scheduling after SEE timing and approval
for an isolated source experiment. 0 €, cloud only.

## Scope and pinned evidence

Opus list `tools/op3600/OP3700-EXPERIMENTE.md` on
`claude/operation-3600-campaign` Git blob
20d1d3e0aad657aa9eab39b33f205e85a0e5a476: #20 is shared Ram endgame
50-move counter/progress/zugzwang; #7 RepUp imminent repetition and #12
targeted selfplay starts belong to Opus. This hypothesis is neither:
do not modify repetition logic, claim rules, static NNUE, training
generation, or any of the KBN/KBB guidance. Do not mix with new
architecture or SEE timing.

Original own source commit 3c6515c8 (local frozen handover):
- `src/search.cpp` SHA256
  8f05125c664ee637434298465e522b6ab5a864a6e1a69b024f6f2c5cb8a0ec9f:
  lines 83–90 repetition bound by halfmove; 116–127 corrected static eval
  scales raw by (220−halfmove)/220, then adds correction; 288 and 369
  reached100 draw except checkmate; 395 suppresses main TT cutoff at hh≥90;
  441–466 NMP calls make_null and returns successful shallow null
  cutoff immediately at depth<15 (or existing nmp_min_ply_); deeper
  verification searches reduced depth.
- `src/position.cpp` SHA256
  556cfca95077b7023ca35dfba120e11798d10610a8e44674aedeceb907f99914:
  lines 424–440 legal pawn/capture zeroing; 454–469 fictional null move
  saves clock, then halfmove=0 and restores it on unmake.
- `src/tt.cpp` SHA256
  431b8f8dab50b1f3d8905a8e7168a27d814e986bcd70cc1a2382b2855eeab616:
  TT probe/store both mix halfmove; mate guard uses remaining 100 halfmoves.
- Own G3 H768 network SHA256
  73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1.
  Use exact same-build original G3 baseline SHA
  51426706edb9e3eecd1c30ac95049a6af57d49a1eb362d8b6f15792527570b7f,
  if new instrumented build OFF cannot reproduce it, stop. Do not combine
  with independently ongoing final-SEE A/B. The above source is old G3,
  not claimed to be the newest Opus engine.

**Actual prior evidence, not proof of clock causality:** practical 72
starts/216 completed games; KRP/KR 12 theoretical win starts yielded
10/12, 10/12, 11/12 conversions at 10k/20k/40k; all 12/12 defender holds at
each budget. Prior root-depth keep experiment failed fresh: 16/16→15/16
wins with 8/8 holds both. Broad NMP disabling at 20k reduced old 29/29
win conversion to 26/29; LMR-off and RFP-off likewise did not help.
The practical critical analysis found eight win-drop events across just
four distinct root orbits and static NNUE ranking of losing/drawing
alternatives often exceeded safe ones (6/8 actual bad move ≥ best safe
child raw cp). Clock is not established as their cause.

Read-only counter summary of the practical full ledgers, stratified by
initial WDL: KRP/KR win-root trajectories at clock≥40: 208 plies from 5
distinct start IDs, at ≥60: 110 plies from 2 IDs, at ≥80: 46 plies from 2;
draw-root trajectories ≥40: 148 plies from 1 ID, ≥60: 88 from 1, ≥80: 29
from 1. These are repeated games/plie counts, not independent samples.
The high-clock loss-of-win examples 00204 at20k/40k and 00226 at20k had
already dropped theoretical WDL at ply1 or ply22, well before their
eventual long sequence. Do not assert high clock caused them. Evidence
receipts: practical-verified.json SHA1b9b55b9eb5545100e0a7da94efdfcc1d81fc5c929e8b653c6b0971ebfaf48a0;
practical-critical-summary.json SHAb2bba04a914b464350f21dbe8e6deec85c487f6569790a3a2422b83b1c64f9d8;
krp-root-verified.json SHA92f76133dc880786c2e6987c754d2236ebe41916cf20f72914e3e117ee12b761.

## Single causal hypothesis

Fictional pass wipes out a real high halfmove count. This is sensible
for the existing repetition bound, but also makes a null subtree see
a freshly reset 50-move horizon and removes the ordinary raw eval
damping. A shallow nonPV NMP cutoff can therefore trust a result which
was unavailable in real legal play before a necessary zeroing move.
This could especially matter in low-material rook+pawn endings with a
blocked passed pawn, mutual checking or zugzwang and no easy zeroing.
It may also be harmless or even beneficial; both old high-clock
root-search evidence and exact null-cutoff witnesses are missing.

Only proposed future intervention, optional OFF by default:
skip the NMP attempt in exact K+R+P / K+R composition (one rook each,
one pawn on either side total, kings only otherwise) if the **current
node's** real halfmove≥60. Leave all else unchanged. Short-circuit the
material check after the clock test; no expensive move enumeration.
Do not globally turn NMP off or change Position::make_null, TT/repetition
history, score scaling, Q-search, LMR, RFP, or claim behavior.
The intended gate includes all current nodes of that material, not
selected formerly failed positions; no TB query, own labels or data
in engine. Counterfactual is only a single conditional at the NMP caller,
not a new architecture or data-generation feature.

## Required causal evidence before code-change decision

First independent actual read-only baseline investigative pass, after
separate scheduling; no candidate built until it supplies the evidence.
A stats-only G3 build (no intentional search behavior change) may report
high-clock exact-class eligible NMP entries and cutoffs that would
return, clock, depth/r, alpha/beta, score, whether verification ran,
and a bounded sample of exact full legal root+search path for offending
non-null-path nodes (null descendants separately tagged). Require
OFF parity on ordinary controls with baseline best move, score, nodes
and completed depth bit-identical; fail if instrumentation perturbs
search. Verify any recorded legal paths with independent replay.
No blanket print every node; sample counts bounded.

To justify changing source semantics, require at least TWO independent
fresh **high-clock root failures** (wrong WDL transition or incomplete
conversion observed in baseline, not simply low own score), with a
logged qualifying NMP false-cutoff candidate on a verified legal main
branch, and at least one reproducible same-window evidence that legal
search without the hypothetical pass does not support its cutoff.
For this latter diagnostic re-search the exact recorded node with the
same depth/window, full legal history, null root disallowed ONLY for
the diagnostic (cold cache vs historical cache difference recorded).
If it can't reproduce, mark unresolved; no promotion and park.
A stats-only binary or transient diagnostic hook is permitted only
under explicit next grant, not under this design. If baseline doesn't
show eligible relevant cutoffs, report mechanism not evidenced and stop.
Do not use synthetic root failures at clock=0 as support.

## Fresh holdout design (to be frozen before any engine query)

Deterministic independent composed *legal* five-piece orthodox starts
from a new numerical seed namespace 20261230_2000_000000, not historical
calibration, earlier KRP/critical tests, KBN/KBB, or Opus #12 starts.
Start each random walk at clock0, valid FEN, no castling/EP irrelevant
in this material. Walk legal quiet non-pawn non-capture moves using a
seeded non-engine RNG to reach h=60/80 for high clock, rejecting
automatic terminal states, third occurrence and malformed histories.
Record complete move stack and FENs, no invented h values. The test
model is deliberately composed-start EVAL_ONLY, not an actual game
population. Stage 0 cap 4,000 deterministic seed attempts / 5 CPU min,
no quotas or labels. Reject if cannot fill cohorts; no posthoc substitute
after observing engine scores.

Freeze 24 high-clock independent roots: 16 wins (8 at h60,8 at h80,
balanced side and pawn color where possible); 8 draws (4+4), test weak
side. Win roots only reference WDL+2 in winning-side POV and
abs(DTZ)+h≤96, so there is a safety margin from 100 for DTZ rounding;
at least 6 in prereg tight-margin band remaining after DTZ 4–12 plies
if feasible. Exclude ±1 cursed/blessed and ambiguous near boundary;
do not infer exact game outcome from DTZ alone. Compare 24
independently composed/legally walked matched low-clock starts:
16 wins/8 draws, h0–16, same material/role/side-to-move,
pawn file/rank bucket and DTZ bucket where possible (matching rules
fixed before oracle selection). Include 12 nontrigger material
controls e.g. KR/KP and KPK, balanced high/low clock where legal,
only as parity/perf controls; no new material feature.
If high-clock controls unfillable under seed cap, record missing
strata and stop; never fake actual legal history.

Syzygy independent reference only, no training or teacher:
KRPvKR.rtbw SHA1100e6deaee14ca9a56b69441208462c02ef45b3f56daa3d75f687eb5cf12319
and KRPvKR.rtbz SHA184ce33fa4dcfa931f7a3b9955662e166287ec203224ae9681d527d3b8cd9c6f
plus required child materials verified against prior checksum manifest.
If oracle sees ±2 but high-clock DTZ is borderline, mark
clock-aware outcome unknown; if no exact legal win-preservation
classification, don't count a correction. For failed seed paths
that were used by the oracle, protect all trajectory state identities,
including rejected candidates. No engine query until frozen full
root/path manifest and exclusion checks, against all existing known
EVAL/UHO combined digest gate plus production DB pinned read snapshot;
exact canonical feature orbit for original and symmetries.
Rerun prospective protection union against evolving production before
any later training. Root, rejected diagnostic oracles, and ALL actual
observed search/PV/played states EVAL_ONLY with SHA/checkpoint;
do not release any of these positions as training data.

## Staged test budgets and stops (not authorized to launch now)

1. Investigate baseline only at fixed 20k and100k per 60 roots:
   ≤7.2M exact requested nodes, ≤180s, one cloud CPU. Cold 1 thread
   Hash64 same net, full history, preserve actual legal PV iterations
   and telemetry. If no causal gate above, park. If candidate justified,
   isolate exact caller guard and verify gate predicates incl h59/60,
   pawn/capture resetting clock, both colors, rook-pawn vs other
   materials, no repeat hash policy or mate-precedence change.
2. Same frozen cohorts paired OFF/ON fixed20k/100k; 240 planned queries
   14.4M exact requested total, outer ≤180s after build, alternating
   order, both cold. Predeclare 100k primary root WDL retention,
   20k secondary. Record actual nodes, completed alignment, PV legality,
   hot NMP counts, cp/mate, wall/NPS and independent reference
   transitions. Only definite WDL failures can be counted; a
   score improvement does not suffice. Require ≥2 additional high-clock
   roots retaining clear win/hold at100k, zero new definite high-clock
   WDL failures, zero new low-clock failures, nontrigger controls
   unchanged under same deterministic node limit, and <5% matched
   median NPS degradation on nontrigger controls. This is a screening
   gate, not a significance claim; if one change in either direction
   or ambiguous/incomplete evidence, stop. No heap of variant tuning.
3. Only on causal + fixed-node pass: 24 high-clock starts ×2 arms =
   48 complete actual games (target side baseline/variant vs fixed base
   opponent20k; same seeds/chess colors; identical per-move 20k nodes,
   legality, host reached-threefold and reached100 rules, checkmate
   precedes draw, no score adjudication; no live bot). The side in a
   theoretical win attempts conversion; in draw attempts hold. Freeze
   200 subsequent plies cap, unresolved separate, no early victory.
   192M requested node worst-case (both sides included; stop after
   10 min one CPU even if incomplete). Gate ≥3 additional conversions
   from the 16 wins, zero lost baseline holds, no newly lost win;
   paired root-bootstrap CI and actual elapsed/node cost. If fewer
   than all 48 complete, disclose and do not pass.
4. Only then consider timed (not now, and not during exclusive SEE):
   fresh independently composed and protected 60 color/condition-
   matched high-clock pairs/120 games 5+0.05, one thread/Hash64 and
   no score adjudication, predeclared ≤30min one cloud CPU; report
   paired conversion/hold and 95% CI, no general Elo. If practical
   win conversion lower, discard. Broad 100 fresh UHO-protected opening
   pairs (200 completed 5+0.05 games, same same-build only, no score
   adjudication, ≤90min one CPU) as safety check when scheduler allows;
   report actual Elo-equivalent and paired 95% CI, no Champion
   promotion. A broad CI crossing material loss is not noninferiority.
   If small targeted gate passed but no broad positive evidence, retain
   only research candidate. Never claim strength from selected endgames.

Expected payoff if true: fix rare false shallow cutoffs near the
50-move boundary, improve genuine rook+pawn progress without widespread
pruning disable. General Elo is unknown and may be too small to
justify even slight NPS loss. Given evidence low-clock failures already
dominate existing KRP/KR losses, this is a cheap falsifiable mechanism,
not a leading promise to solve all endgames. If negative, record and
return to independent strength diagnostics rather than stack more
features. No source modifications in this turn.
