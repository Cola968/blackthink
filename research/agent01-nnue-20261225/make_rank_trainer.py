"""Generate isolated trainer from pinned existing source."""
from pathlib import Path
import hashlib
P=Path(__file__).resolve().parent
src=P.parents[1]/'gen17-pipeline-audit-20261225/tools/nnue_train.py'
assert hashlib.sha256(src.read_bytes()).hexdigest()=='9124618d4aef50fb2e74b1912df9ebd114775e4d8b9f0b0c3e5777fe6c6e9505'
s=src.read_text()
def repl(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a));s=s.replace(a,b)
repl('from n6_wdl_policy import resolve_wdl_lambda','from n6_wdl_policy import resolve_wdl_lambda\nfrom rank_objective import mixed_loss,game_indices,VERSION as RANK_VERSION\nfrom rank_research_guard import guard as rank_guard,preflight as rank_preflight')
repl('    pinned = None\n    teacher_sha = None','    rank_guard(args)\n    pinned = None\n    teacher_sha = None')
repl('    # optional, default-off knobs: keys are added only when used so existing run directories keep an identical config','    if args.rank_weight:\n        cfg.update(rank_weight=args.rank_weight,rank_objective=RANK_VERSION)\n    # optional, default-off knobs: keys are added only when used so existing run directories keep an identical config')
repl('    total_steps = steps_per_epoch * args.epochs','    total_steps = steps_per_epoch * args.epochs\n    rank_plan = rank_preflight(args,train_data,decode)\n    if args.rank_weight:\n        (out / "RANK-COVERAGE.json").write_text(json.dumps(rank_plan,sort_keys=True,indent=2))')
repl('        if frozen_width and (state.get("config") != cfg or not 0 <= state.get("step", -1) <= total_steps):','        if (frozen_width or args.rank_weight) and (state.get("config") != cfg or not 0 <= state.get("step", -1) <= total_steps):')
repl('        loss = (teacher_anchored_loss(net, d, args.wdl_lambda, frozen_width, args.teacher_anchor)\n                if frozen is not None else loss_of(net, d, args.wdl_lambda))','        if args.rank_weight:\n            loss=mixed_loss(predict(net,d), d["score"], d["bucket"], game_indices(rec), args.rank_weight)\n        else:\n            loss = (teacher_anchored_loss(net, d, args.wdl_lambda, frozen_width, args.teacher_anchor)\n                    if frozen is not None else loss_of(net, d, args.wdl_lambda))')
repl('    args = p.parse_args()','    p.add_argument("--rank-weight",type=float,default=0.0)\n    p.add_argument("--rank-synthetic-only",action="store_true")\n    p.add_argument("--rank-lease-receipt",type=Path)\n    args = p.parse_args()')
(P/'nnue_train_rank.py').write_text(s)
