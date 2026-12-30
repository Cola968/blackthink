# OP3700 #20 high-clock KRP/KR NMP — actual Stage A, STOP

Status **COMPLETE BASELINE / CAUSAL GATE FAILED / NO TREATMENT**.
Exact original frozen G3 H768; no semantic search modification.
Stats-only instrumentation in separately compiled copy to log relevant
cutoffs, no change to any return decision. No candidate NMP guard built,
no same-window re-search, no timed test, no production or training,
no local/main/Champion, 0 €. CPU6/7 lease returned.

## Freeze: actual deterministic legal independent starts

Initial beam of 1,187/4,000 deterministic seeds gave 24 high-clock
starts but only four tight margins, so failed interim no-query gate.
Preserved initial manifest and 70,138 EVAL path identities. Within
remaining fixed global seed cap, before any engine query, continued the
same h80 subnamespace to first two compatible tight-margin roots,
replacing two non-tight same-pawn-color/STM roots (all original paths
remain protected). Frozen final 60 distinct starts, 1,474 cumulative
attempts, 24 high-clock KRP/KR (16 wins,8 draws; 12 each h60/h80),
24 independently matched low-clock KRP/KR (16 wins,8 draws),
12 nontrigger KR/KP and KPK controls. Six tight-margin wins 4–12 plies.
Color balance high win roots 8 white/8 black pawn, 8 winner STM/8
opposite, high draw roots similarly balanced. Matching 24/24 role,
STM role, pawn color and file bucket; 22/24 rank bucket and 19/24 DTZ
bucket. Exact full legal move histories supplied with composed orthodox
start FEN; no invented clock, no triple repetitions at roots.

Read-only current protected gate SHA52666dd1023ddeb9dd44d3d20befa00ba713fc37475a0bdffd4a92e5df82a131
combined digest SHA52de653cd76d122f1e8e96df74e31637bb06f0b2d7d1d0ab62f5b86427bc3dcd,
production snapshot 4,789,270 exact keys. Oracle only for independent
stratification/evaluation, verified previous public table checksums,
no foreign label consumption by engine. All oracle-attempt full-path
keys retained, including rejection after reference query; original
interim and resumed rejection counters separate. Final manifest
SHA b841f5fc928b569b2bde0ad05cec5fbc1cf987b07ce3b375eb22b9f4dd548eea;
freeze source SHA ef3edd210120487d233aa28946477b2601b05a63f3b83bc61f266e88f488d21e,
resume source SHA996df4264d2eb1e864f3f5e2810303549ca207f558e50dd1f06c69a03e343f03.

## Actual searches, fixed budgets only

Instrumented baseline copied from exact same-build G3 source; raw
original 51426706edb9e3eecd1c30ac95049a6af57d49a1eb362d8b6f15792527570b7f;
stats binary bc01587cd7f5a0f227f2f559bbc0b663a06fe95778a69717f9f1f7f795d72947,
network 73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1.
Build command g++ -std=c++20 -O3 -DNDEBUG -march=x86-64-v3 -pthread
position.cpp movegen.cpp eval.cpp search.cpp see.cpp tt.cpp uci.cpp
nnue.cpp sha256.cpp evaluator.cpp main.cpp. Instrumented search source
SHA02425779659db37a3419981368af56854015cfa84281eec94fb5c89094c93f89,
stats-only diff SHAb270d818a46e3eabdd9d74ad45b4da803d5d5efac94ac3185e25ed41deec08df.
Runner SHA113383f1f403136d9149e64520a930d98e8b0d091ca1fd7320f650576e603f52.
Probe cold every query, Hash64 one thread, full history, 20k/100k,
all returned moves legal, receipt alignment, every observed iteration
PV and recorded legal cutoff path replayed independently. No in-engine
oracle. Instrumentation capped at 32 witnesses per query; complete
eligible attempt/cutoff counters independent of that logging limit.

144/144 aligned: 120 stats-only baseline queries exact7,200,000 nodes,
24 uninstrumented ordinary-control parity queries exact1,440,000
nodes (additional baseline parity only). All24 OFF/stat pairs identical
played move/cp/depth/nodes/score alignment. Total8,640,000 nodes,
25.877 seconds, exit0. All child oracle WDL/DTZ available. 2,340
reported iteration PV paths and 1,320 recorded cutoff witness paths
legally replayed, no null-ancestry in recorded witnesses.

| Baseline stratum | Queries | Relevant actual NMP attempts | Shallow accepted cuts | Verified accepted cuts | Definite root WDL failures |
|---|---:|---:|---:|---:|---:|
| High-clock KRP/KR |48|16,888|8,282|116|1|
| Low-clock matched KRP/KR |48|0|0|0|0|
| Other material controls |24|0|0|0|0|

Only one distinct qualifying root 202612302000800100: high clock80,
root WDL+2 and DTZ11 (safe reference margin9); 20k played f2c2
(score+273, depth13) reaches independent WDL0, DTZ0. The search had
294 qualifying NMP attempts,123 accepted shallow cuts,32 recorded
witnesses,18 legal shallow witness paths with first move f2c2.
At100k same baseline, identical full history, instead chooses f2f7
(+430 depth15), child WDL−2/DTZ−10, thus preserves the theoretical
win with safety margin. 838 eligible attempts/410 shallow accepted
cuts, 32 recorded witnesses, 1 under played root. A logged relevant
cutoff on a branch is not proof of false cutoff or its role in the
root decision; no same-window legal re-search was authorized once
the two-independent-root threshold failed.

## Decision and protected scope

Preregistered causal gate required ≥2 independent high-clock root
failures plus ≥1 same-window legal-search refutation. Only ONE root
and only at shallow budget, so **FAIL / PARK**. Do not write or test
the NMP-guard treatment or timed match. Mechanism is exercised often,
but repeated harmful effect not shown in this cohort. No Elo, no
generalization to real game prevalence, no change to original G3.
No building new evaluation/training labels or modifying #7 RepUp,
#12 targeted starts, SEE, or NNUE architecture.

Exact freeze 76,719 keys SHAe940501b149c0fe2689e9c5bdec439f02a0cb8deffc74c46bb4dd569a73c41e8;
search root/history/PV/witness keys7,333 SHA dfbea1618e9fe8349654ee1b3a4a8e35cf23c6d69baec9f69440eb1071873f12;
intersection2,298; exact combined81,754 unique keys
SHA12362d6eddfc236b26445744422ea091b87b3d1144dea204406c5ecffab80e04.
Source and all raw artifacts in separate private archive. Query ledger
SHAe296120cba6a0ab1fd206844e99f6fada68126756a68036985e956bd7b4028ae;
receipt SHAf128b41abf18d345e91b0c2196d9a4ee3d914caedb106aa8068e6c03a77783d2.
Parent receives key union for prospective training holdout updates;
not training-released. No observed source changes to original G3.

Private archive SHA256 368f1aa3e7ee20a3a8616878a4817b6129171ffbaf088b89651ee1ab8de8ea7c.
