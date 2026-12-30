# OP3700 exact +84cp draw opportunity and independent repetition suite

Status: EVAL_ONLY, no live bot/search change, no training or Champion.
Frozen G3-E04 executable 2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa;
network 73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1.
Single-thread Hash64 cold UCI at fixed nodes; actual completed-score alignment
recorded. Full UCI logs and independent legal/TB references privately archived.

## Exact case: not an established NNUE or rule bug
GID4200000003 at ply81 Black, legal prospective third occurrence e8e6. Root
20 pieces (middlegame); no TB adjudication available. The **actual original
game played e8d8, +70cp warm 20k**, and ultimately lost. e8h8 +84 was a later
cold free search on the same board/history, NOT the actual move that lost.
No claim that e8h8 caused the original loss.

| Full history cp STM | 10k | 20k | 40k | 100k | 200k |
|---|---:|---:|---:|---:|---:|
| Free best | +86 | +84 | +83 | +109 | +92 |
| Forced e8e6 repetition | 0 | 0 | 0 | 0 | 0 |
| Forced e8h8 | -131 | +96 | +35 | +15 | -131 |
| Forced actual e8d8 | +65 | +70 | +70 | +100 | +23 |

Free best moves c6d7/e8h8/e8c8/c6d7/g5h6 respectively. FEN-only forced e8e6
scores +86/+86/+111/+84/+73 because history omitted; full-history claim
recognition works. Static root NNUE +105cp and classical +63cp STM, both favor
Black mildly; repeat child NNUE -60/classical -68 STM White; continuation child
NNUE -82/classical -55 White. Root positive bias is not uniquely attributable
to NNUE. Forced e8h8 sign changes under depth suggest search/horizon sensitivity;
free alternatives remain positively evaluated even at 200k. The claim is a
guaranteed draw option, but objective value of best continuation is unproven.

Independent full actual replay 140 plies after original claim. Black later
had other legal claims at ply141/143, then White deviated g3h4 at ply144.
100k free search there scored 0, forced actual g3h4 +260 White. Black no
claim at145; White +190. At ply153 Black actual e7f7 forced gives White +344
versus free e4c6 White +196 (estimated move regret 148cp, not a proof of
the decisive error). White +338 at154 and +674 at161. First available
independent five-man Syzygy root ply200 White WDL+2. No exact earlier
theoretical conversion point established. The later loss cannot establish
that the middlegame claim root was objectively lost. Higher-node and ablation
work assigned separately; do not infer general strength from this outcome.

## Fresh independent composed root suite
Frozen manifest SHA a37c86e4face25f83bdfedb8894fa795c1ad13f4018f579837094a80bbded4c4
before own searches. 36 legal composed histories, six per bare-board Syzygy
WDL {-2,0,+2} x {current,prospective third repetition}, variety of material,
seed370020261230. All 144 path orbits mutually disjoint and not present in
preswitch protected digest or live dedup snapshot at freeze. TB files hashed
in manifest, evaluation only; no foreign training labels. WDL describes
board value without optional historical claim, not value of actual claimable
position. Current third occurrence is already terminal in Lichess bot source
model; those cases test FIDE optional claim/search history, not actual bot's
turn. Legal path from composed FEN verified; no claim of standard-start
historical provenance.

450 cold own searches completed across all five budgets (61.09 seconds).
For prospective losing cases full history chosen move reached third repetition
6/6 at every budget (30/30 repeated correlated trials), FEN-only 6/30.
For prospective winning cases full history avoided third repetition and
preserved WDL+2 all 30/30, FEN-only reached unwanted third 6/30. Current
losing and winning categories likewise full-history behavior correct on all
30/30 each. All 90 forced exact prospective witnesses scored exactly 0.
WDL0 mostly zero or small positive; one selected bare-board losing move
reaches immediate repetition draw, so not an actual legal-rule loss.
This is small controlled evidence: native repetition recognition works on
these straightforward exact endgames; history transport is necessary.
Does not generalize to all complex positions or establish Elo.

## Offline host rule fixtures and feasibility
39/39 PASS, source-based host model, no real API call/account/challenge.
FIDE current/prospective claim availability modeled separately from mandatory
fivefold/75; correct current and prospective legal witness, no FEN-only
repetition, no illegal witness, current reached third auto under Lichess bot
source model, reached 50 auto, mate precedence.
Official Lichess source inspected 30 Dec 2026 master (not a deployed pin):
Drawer.scala autoThreefold bot-account condition, RoundAsyncActor.scala
threefold move event, scalachess Variant.scala autoDraw halfmove>=100.
No verified controlled separate account or live adapter in frozen G3 source;
no live challenges, credentials, bot change or assertion actual deployed
behavior. See prior competitive-claim-audit report for official URLs and
abandonment-only claim-draw API distinction.

## Scope and evidence
No resource cost beyond existing free cloud CPU7, all bounded. Complete raw
reports, scripts and UCI logs in owner-only archive. EVAL path/root/observed
PV union 3,151 exact orbit keys SHA fa839cb990641963435817bc5c3c61bbc079cb77fa5ace0721be11c1de61aede,
must add to protected union and recrossjoin historical and future quarantine.
No training release, no relabel, no live change.
