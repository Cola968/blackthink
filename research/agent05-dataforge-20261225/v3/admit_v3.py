#!/usr/bin/env python3
"""Convert independently verified V3 artifacts to AG01 input ONLY after exact substantive admission approval.
No generation/training; never creates its own approval.
"""
import argparse,json,collections,os
from pathlib import Path
import label_v3 as l

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--source-verify',type=Path,required=True);p.add_argument('--label-verify',type=Path,required=True);p.add_argument('--devref-verify',type=Path,required=True);p.add_argument('--admission-review',type=Path,required=True);a=p.parse_args();root=a.root.resolve(strict=True);src=root/'day25-expansion/agent05-v3-normal-20k';dev=root/'day25-expansion/agent05-v3-normal-devref200k';out=root/'day25-expansion/agent05-v3-normal-admitted'
 sv=json.loads(a.source_verify.read_text());lv=json.loads(a.label_verify.read_text());dv=json.loads(a.devref_verify.read_text());l.need(sv.get('source_run')==l.SOURCE and sv.get('status')=='SOURCE_GATE_REVIEW_PENDING' and sv.get('independent_replay')is True,'source independent release missing');l.need(lv.get('status')=='LABEL_PACK_REVIEW_PENDING'and lv.get('independent_replay')is True and lv['source_receipt_sha256']==l.sha(a.source_verify),'label independent release mismatch');l.need(dv.get('status')=='DEV_REFERENCE_REVIEW_PENDING'and dv.get('independent_replay')is True and dv['label_verify_sha256']==l.sha(a.label_verify)and dv['whole_game_disjoint']is True and dv['teacher_gen13_sha256']==l.GEN13 and dv['teacher_nodes']==200000,'dev independent release mismatch')
 gate=json.loads((src/'LABEL-GATE-PRE-ADMISSION.json').read_text());l.need(all(lv.get(k)==v for k,v in gate.items()),'label actual gate mismatch');ref=json.loads((dev/'DEV-REFERENCE-RECEIPT.json').read_text());l.need(all(dv.get(k)==v for k,v in ref.items()),'dev actual receipt mismatch')
 for name,key in [('FULL-HISTORY.jsonl','full_history_sha256'),('ROW-BINDINGS.jsonl','row_bindings_sha256'),('manifest.json','manifest_sha256'),('TEST-METADATA.jsonl','test_receipt_sha256')]:l.need(l.sha(src/name)==lv[key],'label artifact mismatch')
 l.need(l.sha(dev/'DEV-REFERENCE.jsonl')==dv['data_sha256'],'dev reference data mismatch')
 expected=dict(schema='AG05_AG07_COORDINATOR_V3_ADMISSION_V1',source_scope='V3_NORMAL',source_run=l.SOURCE,source_verify_sha256=l.sha(a.source_verify),label_verify_sha256=l.sha(a.label_verify),devref_verify_sha256=l.sha(a.devref_verify),full_history_replay_pass=True,labels_quality_pass=True,new_test_frozen=True,new_independent_dev_reference_frozen=True,exclusions_checked_for_research_scope=True,research_training_authorized=True,production_approved=False,champion_approved=False,global_historical_clearance=False,protected_test_used=False)
 l.need(json.loads(a.admission_review.read_text())==expected,'substantive independent AG07 plus coordinator admission review mandatory')
 rows=l.readj(src/'ROW-BINDINGS.jsonl');counts=collections.Counter(q['split']for q in rows);l.need(counts['train']>=10112 and counts['validation']>=2500 and counts['test']>=64,'admission size')
 for q in rows:l.need(q['source_scope']=='V3_NORMAL'and q['source_run']==l.SOURCE and q['independently_released']is False,'pre-admission row provenance');q['independently_released']=True
 raw=l.jl(rows);g=dict(schema='BT-NIGHT-H512-INPUT-v1',source_scope='V3_NORMAL',source_run=l.SOURCE,teacher_gen13_sha256=l.GEN13,teacher_nodes=20000,synthetic_only=False,independent_source_release=True,full_history_replay_pass=True,labels_quality_pass=True,research_training_authorized=True,new_dev_frozen=True,new_test_frozen=True,new_independent_dev_reference_frozen=True,exclusions_checked_for_research_scope=True,production_approved=False,champion_approved=False,global_historical_clearance=False,protected_test_used=False,source_gate_sha256=l.sha(a.source_verify),label_gate_sha256=l.sha(a.label_verify),new_test_receipt_sha256=lv['test_receipt_sha256'],new_dev_reference_receipt_sha256=l.sha(a.devref_verify),rows_sha256=l.h(raw),admission_review_sha256=l.sha(a.admission_review))
 l.need(l.preflight(root,0,len(raw))['ok'],'storage gate');out.mkdir(mode=0o700,exist_ok=False)
 for name,b in [('ROWS.jsonl',raw),('H512-INPUT-GATE.json',l.canon(g)+b'\n')]:
  with (out/name).open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
 fd=os.open(out,os.O_RDONLY);os.fsync(fd);os.close(fd);print(json.dumps(dict(g,counts=dict(counts),input_gate_sha256=l.sha(out/'H512-INPUT-GATE.json')),sort_keys=True))
if __name__=='__main__':main()
