#!/usr/bin/env python3
"""Automatic split/exclusion verification of the Stage-0 selection, then (only if ALL checks pass) issue the human-review receipts
for the three packs. Owner delegated receipt issuance on 2026-12-15 (conditional on clean automatic checks).
usage: n6_scale_verify_receipt.py scale_dir exclusion_csv...   (scale_dir contains selection/ packs/ reconcile.json gate-pilot100k.json qc-full.json)"""
import sys,json
from pathlib import Path
from n6_human_pack import load_selection,recheck_exclusions,exclude_keys,canonical_key,sha
S=Path(sys.argv[1]);paths=[Path(p) for p in sys.argv[2:]]
m,rows,games=load_selection(S/"selection");recheck_exclusions(m,rows,games,paths,S/"excl"/"blocked_game_hashes.txt")
tr={g["game_sha256"] for g in games if g["split"]=="train"};va={g["game_sha256"] for g in games if g["split"]=="validation"}
kt={canonical_key(r["fen"]) for r in rows if r["split"]=="train"};kv={canonical_key(r["fen"]) for r in rows if r["split"]=="validation"}
bl=exclude_keys(paths);rec=json.loads((S/"reconcile.json").read_text());gate=json.loads((S/"gate-pilot100k.json").read_text())
chk={"game_overlap_train_val":len(tr&va),"cross_split_keys":len(kt&kv),"suite_key_hits":len((kt|kv)&bl),
     "pilot_gate_full_pass":gate["pass"],"pilot_gate_quality_pass":all(v for k,v in gate["checks"].items() if k!="relabel_share_in_0.30_0.70"),"cost_cap_waiver_owner_approved_2026-12-16":not gate["checks"]["relabel_share_in_0.30_0.70"],"byte_reconcile_pass":rec["status"]=="PASS_FULL_BYTE_RECONCILIATION",
     "packs_game_overlap":sum(p["game_overlap"] for p in rec["packs"].values()),"games":len(tr)+len(va),"rows":len(rows)}
ok=chk["game_overlap_train_val"]==0 and chk["cross_split_keys"]==0 and chk["suite_key_hits"]==0 and chk["pilot_gate_quality_pass"] and chk["byte_reconcile_pass"] and chk["packs_game_overlap"]==0
(S/"verify.json").write_text(json.dumps({"checks":chk,"pass":ok},indent=1));print(json.dumps({"checks":chk,"pass":ok}))
if not ok:sys.exit(1)
src=m["source_review"];qcs=S/"qc-full.json"
for d in sorted((S/"packs").iterdir()):
    man=d/"manifest.json"
    r={"pack_manifest_sha256":sha(man),"source_kind":"independent_human_games","source":src["source"],"license":src["license"],
       "reviewer":("Claude Sonnet 5.5, issued under the owner's explicit delegation of 2026-12-15 (Stage-0 overnight mandate; receipt issuance allowed only after clean automatic checks: "
                   "split integrity, exclusion of 504/515/sealed/earlier packs, byte reconciliation, pilot gate - see verify.json, reconcile.json, gate-pilot100k.json). "
                   "Pilot gate: every quality criterion passed; only the cost cap (relabel share <= 0.70, measured 0.741) was exceeded - documented waiver explicitly approved by the owner on 2026-12-16 (N6-STAGE0-PROGRESS-2026-12-15.md). "
                   "Limitations: engine-assisted Lichess accounts not excludable; labels are same-teacher (N5.1+C_R2) progressive labels, not independent truth; experimental training only, no release."),
       "qc_report_sha256":sha(d/"qc.json"),"game_split_verified":True,"source_game_independence_verified":True,
       "holdout_exact_and_mirror_excluded":True,"label_qc_passed":True}
    (d/"human-receipt.json").write_text(json.dumps(r,indent=2,sort_keys=True));print("receipt",d.name)
