# Main-search in-check LMP / historical quiet evasion diagnostic — negative

Status COMPLETE EVAL_ONLY, predeclared causal gate FAILED, no search
behavior patch, no further queries/heuristic changes or timed match.
Cloud CPU7, 0 €, no local/foreign labels/training/main/Champion.
Disk floor4.2GiB observed maintained (4.6GiB shown).

## Source and independence

Current Opus experiment list branch claude/operation-3600-campaign
tools/op3600/OP3700-EXPERIMENTE.md blob4aae0a417f54770f5a02ef45979576dd7df55d70
and private issue #57 read. Not Opus LmrLearn, QsChk, uncertainty,
RepUp or architecture work. Prior Ram broad pruning, KRP root keep,
CorrectionHistory, pawn-tempo RFP, root-depth and QS negative tests
not retested. Prior QSevasion test had local omissions/raises but
failed technical gate; this check exclusively concerns MAIN search
at ply1, never qsearch. Original search source SHA
8f05125c664ee637434298465e522b6ab5a864a6e1a69b024f6f2c5cb8a0ec9f.

Source mechanism: main search shallow LMP line511 can activate even
in check once best is finite. In check improving remains false,
default LmpBase3/LmpMul104 means threshold2 at depth1,3 at depth2.
MovePicker EVASIONS drops future quiet moves if skip_quiets set.
A checking move could appear too good if an opponent's stronger
quiet defense is skipped at useful depth. Hypothesis only, not a bug
proof. A previous broad pruning test does not isolate this condition.

Read-only screen of 512 complete recorded calibration game histories
(the decisive results score-adjudicated, not terminal actual games).
Historical source PGN SHA87d967aae0c08464cd180b4923cf4e3c6335f53250fa94b5fd073b4b191e1441.
Found 447 loss /1350 draw /117 win G3 check events where actual
opponent reply quiet and at least three legal quiet evasions.
Five distinct loss games prior own CP in [-150,300], next own CP drop
≥100; freeze largest drop per independent source game, no previous
selected exact roots/game IDs from inspected prior diagnostic manifests.
Five stable draw/win geometry-matched controls abs(CP drop)≤50.
Control geometric match exact checking/reply piece, queens, quiet
evasion count; prior CP and ply imperfect (control #19 difference234cp,
#21 ply difference159), not a population-statistical panel.
No Claude81 overlap guarantee because exact historical source ledger
not available. Full ten original source game paths already protected
in calibration; 1771 existing keys SHA
17890bbf7de8307561e2a7f7d9e108a7c6d513e49dfe213c0d112fef98a3e77d.
All original histories and PGN comments in frozen manifest SHA
0d4e129339fcf97b72978a883e37021df6ece9afd9c94041a23b9bc30a708dd9.

## Actual diagnostic

Observer-only source records actual skips at ply1 when root move
matches historical checking move; records omitted historical reply,
search depth/window/current best/root iteration/FEN; no change to any
decision, including no different treatment arm. Stats-only source
SHAadae7c4c9bc896d5cb16ee69056b4a99aabea7ff9a6b12b75766743cd431166f;
same-build frozen G3 baseline SHA
51426706edb9e3eecd1c30ac95049a6af57d49a1eb362d8b6f15792527570b7f;
observer binary SHA6b7d0c71386eef7e9663e295a00cecb1861b66b0433be10650596be770a261ef;
G3 own H768 network SHA73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1.
Build same g++ -std=c++20 -O3 -DNDEBUG -march=x86-64-v3 -pthread.
Cold process, Hash64 one thread, book OFF. Controls first BASE/stats
free200k parity; all 5/5 exact (played, cp, depth, nodes, alignment).
10× main root free/forced checking move at200k/1M, opponent child
free/forced historical quiet reply at200k, extra5 parity baseline
queries, exact plan65 queries /29M nodes, no further.

65/65 legal completed telemetry, all aligned, exactly29,000,000
nodes,37.273s wall. 40 observer queries, 186 main LMP activations
in targeted historical check child,336 quiet evasion omissions,
58 exact historical reply omitted events. All58 legal witnessed
paths separately raw-replayed, all 1611 actual iteration PVs
independently raw-replayed; no omitted reply within final−1 root depth
of any completed query; latest actual omission root iteration6.

| Source game | Historical own prior→next CP | quiet replies | target omissions across four stats queries | latest root iteration omitted | own 1M forced check | opponent child 200k free / forced actual, G3 POV |
|---|---:|---:|---:|---:|---:|---:|
|380 loss|−15→−237|4|0|–|0|−43 /0|
|152 loss|−130→−332|5|10|6|−299|−105 /−290|
|219 loss|−22→−178|3|0|–|−39|−17 /0|
|149 loss|0→−138|6|0|–|0|0 /0|
|359 loss|−41→−154|6|0|–|−15|−74 /−21|
|388 control|0→0|4|20|5|0|+6 /0|
|21 control|0→0|5|12|6|0|0 /0|
|19 control|+212→+180|3|0|–|+198|+119 /+105|
|100 control|0→0|6|8|4|0|+33 /+70|
|317 control|0→0|6|8|3|0|0 /0|

Only 1/5 loss roots had any historical reply skipped vs 4/5 stable
controls. No near-final omission across any root. In #152 only, own
free root prefers a8d5 at−92/−122 at200k/1M while forced a8d5
−241/−299; opponent free child b3a3 gives G3−105, forced actual
c3c4 −290. This is a fixed-node restricted-root instability, not
evidence that a shallow early LMP omission caused final margin;
root/forced search trees differ and objective result unknown.
No stronger replicated causal pattern. Other four loss historical
score drops are not reproduced by this particular mechanism.

Predeclared requirement ≥2 independent loss cases with historical
quiet reply omission in main near final completed root iteration
and matched forced/free evidence fails (0 near-final). **PARK.**
Do not modify LMP, SEE, Qsearch, architecture or train these
positions. No Elo claim, no further CPU use.

Actual receipt SHAdbe1f58a7a23e0a0bbee841b174710871f77b5c42f4fd5d16514bb42749c9657,
raw ledger SHA2d32e8368ff19df708517d415bd452ded36e6b51ad1631d775cb43e5c5f21e62,
raw UCI SHA14dd4d3bc1076eef84debddf4c806e5baa14e31d999bd5f1c6f275afd36e8df4,
independent raw proof SHAc7a313aabdaaf2f050e4f4eede00bad6678b323b321b66a50da40dec22cce2e9.
Newly observed actual paths4,248 exact keys SHA
0e52ff5b438beced5f2fd8bd14b3486a589b31967edfb8d9f1ab664bd0af43c8;
full selected source paths1,771 known; combined4,739 unique keys
SHA04660d172e8e5d51b18dd531253350e306fc314d0291315ae8747851bdc7967a.
All EVAL_ONLY. Entire selected calibration game indices already held;
no new training GID needed. Future holdout union must incorporate
all combined keys; no labels from these games.

Private archive SHA256 89a479a227464d5c88dfdd2b3681586bceca6ad7feeaec2bdc26ea9f1d159420; stats-only diff SHA686ac4444ce44c0db19748e62796e5a845d45611c3e032ec25a33231bca772aa.
