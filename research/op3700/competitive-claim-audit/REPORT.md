# OP3700 competitive claim audit (30 Dec 2026, EVAL_ONLY)

## Verified local source and protocol
Frozen G3-E04 source archive 3c6515c8, executable SHA256
2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa,
network 73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1.
No code modification, no bot/API action, no match submission, no training or Champion.
Own source SHA256:
* src/uci.cpp 9b7fc61d71bdfd66d890c9ac7463e8c8e205c0947b5e6c80c2bbee6b08a7f53a
* src/search.cpp 8f05125c664ee637434298465e522b6ab5a864a6e1a69b024f6f2c5cb8a0ec9f
* src/position.cpp 556cfca95077b7023ca35dfba120e11798d10610a8e44674aedeceb907f99914
* src/selfplay_main.cpp 26fff79c89f1838821c8d7d07b8700d7bfa3c847489636283b24888ae12369a7
* tools/match.py 8dddcdd56eddbe77c36576318c9e6d612586011d3ac92f86d31970ea8bfc4bde
* tools/op3600/match.py e812f8891f5e5ca0302e6b62c5d1a9774e67c3a9082d98954c3c60b9f7276d3b

UCI cmd_position (227–248) retains actual history when given moves. UCI cmd_go
(326–332) emits bestmove and optionally ponder; 0000 is no-move, not a draw claim.
Search is_repetition (84–91) treats search-path repetition as cycle avoidance,
genuine third occurrence from game history; qsearch (286–288) and nonroot
search (367–370) return draw at repetition/halfmove >=100, mate priority for
the clock case. Root bypasses this nonroot return; legal move generation still
produces a bestmove if host asks to play an already auto-drawn position.
Native position key includes legal EP only and castling rights (181–209).
A search draw value is not a legal claim sent to an arbiter. The legacy
tools/match.py (54–59) auto-ends all claim opportunities before asking either
engine; native selfplay_main.cpp (86–121) similarly treats all optional current/
prospective claims as terminal, with simplistic prospective 50 test. Both are a
specific simulation convention, not selective FIDE claims. The Op3600 Fastchess
wrapper uses score draw and resignation adjudication; no independent assertion
about actual binary or competition protocol. No actual Blackthink Lichess
adapter is present in this frozen source tree; no deployment inspection.

## Actual bounded G3 root probes
Seven existing EVAL-only claim positions from four previously protected actual
trajectories, compared full legal history versus equivalent FEN-only cold
search, at the underlying 10k/20k budget, one thread/Hash64. 14 legal UCI
searches. Five additional counter-only FEN fixtures on the already-protected
first board at 98/99/100/149/150 halfmoves, 10k. Total 19 legal bestmoves,
no new protected orbits (all seven keys subset of original 1,042 prototype
keys; hash 7828ea2a82aac9f82820f0217cf224588eda46a88dcc99b9017fa42409ddf953).
Actual structured reports and full raw UCI input/output logs archived privately.

* 10k eventual loser GID4200000000: FIDE prospective threefold witness g7g6,
  full history chooses g7g6 (0cp), child third repetition; FEN only g7f7 (-2cp).
* 20k eventual loser GID4200000003: valid prospective e8e6, but full history
  chooses e8h8 (+84cp), does not realize the draw, subsequently lost in the
  actual original selfplay. This is a genuine failure to take an available
  drawing opportunity, NOT an independent proof of optimal win probability or
  a measured general Elo loss. A score-only <=0 policy misses this case.
* Both winner-only positive cases chose different continuation (+1118/+834cp);
  legal claims would have thrown away their later actual wins.
* Current 3fold always retains a legal bestmove; FEN-only cannot prove a
  repetition, history must survive transport. At 99 halfmoves prospective 50
  is legal, at 100 current 50 legal, at 150 independently mandatory 75 draw;
  UCI root nonetheless returns g7g6. Host must stop already terminal games.

Independent previous pre-switch six rule fixtures, native helper, and actual
claim-positive V2 loser/winner cases verified exact legal witness, no relabel,
mate precedence, castling/right and EP distinction. These are policy/rule tests,
not a tested competitive intervention.

## FIDE versus Lichess rules and verified public host source (read 30 Dec 2026)
FIDE laws (effective 1 Jan 2023, articles 9.2, 9.3, 9.6):
https://handbook.fide.com/chapter/e012023 . Current/prospective third repetition
and current/prospective 50 moves are claims by the player to move; fivefold and
75 automatic, mate wins at boundary. Claim intent/valid move where prospective
belongs to the arbiter/client, not generic native UCI.

Lichess official public sources retrieved from master (not an immutable deployed
server revision; source-based inference only, no live bot test):
* https://raw.githubusercontent.com/lichess-org/api/master/doc/specs/tags/bot/api-bot-game-gameId-claim-draw.yaml
  The claim-draw endpoint is for a disconnected/abandoned opponent, not a
  repetition/50 claim. Do not misuse it.
* https://raw.githubusercontent.com/lichess-org/api/master/doc/specs/tags/bot/api-bot-game-gameId-move-move.yaml
  Optional offeringDraw is offer/agreement metadata attached to a valid move.
* https://raw.githubusercontent.com/lichess-org/api/master/doc/specs/tags/bot/api-bot-game-gameId-draw-accept.yaml
  draw/yes offers or accepts, not a general guaranteed unilateral rule claim.
* https://raw.githubusercontent.com/lichess-org/lila/master/modules/round/src/main/Drawer.scala
  lines20–36 checks bot account in automatic thirdfold selection; lines39–42
  and71–72 finalizes valid reached third repetition.
* https://raw.githubusercontent.com/lichess-org/lila/master/modules/round/src/main/RoundAsyncActor.scala
  lines263–269,405–414 trigger server's automatic repetition handling after a
  repeating move; lines220–224 enforce abandonment conditions for force draw.
* https://raw.githubusercontent.com/lichess-org/lila/master/modules/bot/src/main/BotPlayer.scala
  lines19–29 route legal bot move and optional draw offer; lines98–106 separate
  force-claim endpoint.
* https://raw.githubusercontent.com/lichess-org/scalachess/master/core/src/main/scala/variant/Variant.scala
  lines133–134,157–158: automatic draw at 100 halfmoves and fivefold;
  https://raw.githubusercontent.com/lichess-org/scalachess/master/core/src/main/scala/Position.scala
  lines105–110: mate/stalemate precede auto draw.

Thus Lichess source supports automatic reached third occurrence for bot games,
and automatic reached 50 moves, unlike optional FIDE pre-move claims. Strategy
must choose a legal repeating/clock-reaching move where beneficial, and wait
for authoritative server status; no invented claim API or 0000. Do not assert
that dev master exactly matches deployed server. General actual tournament
adjudication likewise belongs to host configuration.

## Proposed future separate tests, not deployment
1. Freeze actual historical own claim cases as EVAL_ONLY. In controlled FIDE-
   modeled host, automatic outcomes first; optional claim available as legal
   explicit action with full history and validated current/prospective witness.
   Compare continue versus draw as 0.5 points, using calibrated expected game
   score and uncertainty, not raw CP alone; verify against independent future
   continuations. Never infer outcome from a score or manufacture claim.
2. In separate Lichess-mode local simulator enforce reached 3fold/50 terminal
   per source, enumerate legal draw-reaching move versus best other continuation,
   compare fixed-node and time tests with fresh disjoint independent cohort and
   actual legal game results. Score-only claim pilot rejected (later winners
   lost); no new native search or bot code here.
3. For NNUE/data use keep entire V2 holds now. Preserve actual natural WDL
   distinct from a potential claim counterfactual. Historical original 982
   affected games, 88,415 retained rows; 65,837 before first eventual-loser
   claim (upper bound for salvage), 22,578 at/after. A more conservative
   future CP-only candidate pool uses rows before first claim of either side,
   require exact aligned completed own teacher label, quiet eligible position
   with no current/prospective claim, legal trajectory and full historical/
   UHO/EVAL-only gate. No WDL relabel and no release today. For fixed λ=0
   (score-only) use explicit WDL-mask/zero training weight and matched
   phase/CP/size/compute control; post-claim positions separate experiment only
   because board-only NNUE omits history/clock and CP may encode search draw.
   WDL-sensitive datasets remain strict whole-game hold until separate validated
   actual game-policy and historical holdout clearance; no automatic draw label.
   Compare paired game strength, not validation loss, no Champion.
