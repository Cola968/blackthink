# OP3700 queen-present quiet-threat diagnostic preregistration

Status PREREGISTERED_WAIT_ROOT_REVIEW, no engine searches. Frozen manifest
SHA ec37a8fde7a654e34d3af831e6c274c48b27d1fa345437b4cf7fe753bd2cf1bc.
Source exact calibration diagnostic manifest SHA28bb9b308ac3f11fcb02a49098e254711859c4634a900e303c72205f0f152a0d;
all eight loss cases and one distinct draw control previously EVAL_ONLY.
Loss indices333,205,264,442,298,163,115,84; draw control102.
Draw case123 removed because same exact root orbit, FEN, played move and G3
score decline as loss442; retain as qualitative evidence that later course
can change reported result, never as independent paired case.
All legal full standard histories, actual own move and opponent reply,
opponent-turn child and actual-reply root, exact own/opponent comment
score kind/depth/perspective frozen; 698 known path keys SHA
f384921c9eaf2876065e838d3386c138fec4708d7bbc8f6e607b5a1574d54582,
all subset of established calibration exclusions. No new keys until queries.

AG03 independent runner-up manifest checked explicitly: zero selected game
ID overlaps and zero exact root/own-child/actual-reply orbit overlaps with
its evaluation output. Claude's reported 81-loss diagnosis exact game IDs/
root-key ledger not available in cloud or inspected claude/op3700-search
docs/tools tree; cannot certify non-overlap. Ask for exact protected root
keys/game IDs if required, never teacher labels. Research question is
distinct even if some same positions: isolated final SEE fix vs exact
same-build baseline with same H768 own net and all other search options
unchanged. No architecture changes or threat-feature training; Opus owns
those. No broad pruning ablation or duplicate NNUE study.

## Proposed bounded diagnostic only (wait explicit root review)
Baseline binary SHA51426706edb9e3eecd1c30ac95049a6af57d49a1eb362d8b6f15792527570b7f;
final SEE SHA2ec5b58d70077210bfa50c08bf1d79fd248de841d901c76ecf21024b3140896a;
G3-E04 net SHA73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1.
Threads1, Hash64, cold each full legal history, fixed nodes, record actual
nodes, cp/mate, completed move alignment, legal PV, and G3 POV/STM. Root
free vs forced historical own move at200k/1M; opponent child after
historical own move free vs forced historical reply at200k (flip score
perspective back to G3); after actual reply free200k. Optional static
NNUE/classical on each exact board same net, separate from search. 9
cases×2 arms×7 queries=126,54M maximum nodes, outer timeout240s.
No outcome-conditioned changes to predetermined roots after results.

Purpose: if actual reply appears as good at opponent child but root
does not account for it, compare same-net SEE change and search depth;
if both arms stable and own static evaluation differs sharply along
actual continuation, report evidence of static/horizon issue but do not
train specifically on these positions or claim objective correctness.
If free/forced results differ, remember root move restriction changes
search tree. If no repeated supported failure pattern, park. Only one
distinct draw control and all decisive original results adjudicated,
so no independent Elo claim and no externally calibrated strength.
All newly observed PV child/orbit keys must join EVAL_ONLY protection
before any eventual training. No execution before root review of current
SEE timed/QA results.
