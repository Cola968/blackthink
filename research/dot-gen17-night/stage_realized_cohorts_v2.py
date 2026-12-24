#!/usr/bin/env python3
"""Stage independently audited realized-only per-shard manifests; never create gate receipts."""
import argparse,hashlib,json,pathlib,shutil,sys,zipfile,collections
P=pathlib.Path(__file__).resolve().parent;N=P.parent/'gen17-night'
sha=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
parser=argparse.ArgumentParser();parser.add_argument('--audit',type=pathlib.Path,required=True);parser.add_argument('--audit-sha',required=True);parser.add_argument('--expected-rows',type=int,required=True);parser.add_argument('--out',type=pathlib.Path,required=True);z=parser.parse_args();audit=z.audit;assert sha(audit)==z.audit_sha and z.expected_rows>0
a=json.loads(audit.read_text());assert a['status']=='TECHNICAL_PASS_RESEARCH_QUARANTINE' and not a['training_authorized']
receipts=json.loads((N/'archive-receipts.json').read_text())
out=z.out;out.mkdir(exist_ok=False)
proof={n:N/n for n in ('realized-parity-receipt.json','realized-parity-raw.json','realized-parity-tech-keys.txt')}
assert sha(proof['realized-parity-receipt.json'])=='6168316e945afa34dfc98b0c00e79de849d3b814abf1b146557b387f02c44000'
for n,f in proof.items():shutil.copyfile(f,out/n)
def ref(f):return {'file':str(f.relative_to(out)),'sha256':sha(f)}
specs=[];tot=collections.Counter()
for name,lineage in a['shards'].items():
 d=N/name;report=json.loads((d/'REPORT.json').read_text());archive='GEN17-Independent-'+name+'.zip';receipt=receipts[archive]
 assert receipt['remote_readback'] and sha(N/archive)==receipt['sha256']
 assert sha(d/'REPORT.json')==lineage['report_sha256'] and sha(d/'retained.jsonl')==lineage['rows_sha256'] and report['eligible_local_candidates']==lineage['counts']['retained']
 dst=out/name;dst.mkdir();needed=['REPORT.json','retained.jsonl','games-complete.jsonl']+[f.name for f in sorted(d.glob('worker*.jsonl'))]
 for f in needed:
  assert f=='REPORT.json' or sha(d/f)==report['files'][f]
  shutil.copyfile(d/f,dst/f)
 spec={'schema':'GEN17_OWN_NATIVE_RESEARCH_V1','cohort_id':name,'teacher_sha256':report['network_sha256'],'driver_sha256':report['engine_sha256'],'sampling_stride':5,'budgets':[40000],'producer_report':ref(dst/'REPORT.json'),'rows':ref(dst/'retained.jsonl'),'games':ref(dst/'games-complete.jsonl'),'raw':[ref(dst/f) for f in needed if f.startswith('worker')],'separation_proof':ref(out/'realized-parity-receipt.json'),'research_only':True,'training_authorized':False}
 sp=out/f'COHORT-{name}.json';sp.write_text(json.dumps(spec,indent=2,sort_keys=True)+'\n')
 specs.append({'cohort':ref(sp),'source_archive':archive,'source_receipt':receipt,'retained':report['eligible_local_candidates'],'split_counts':report['split_counts'],'source_seed_range':report['seeds']})
 tot.update(report['split_counts']);tot['retained']+=report['eligible_local_candidates']
assert tot['retained']==a['totals']['retained']==z.expected_rows
master={'status':'STAGED_QUARANTINE_ONLY_NO_TRAINING_AUTHORIZATION','training_authorized':False,'source_independent_replay_audit_sha256':sha(audit),'counts':dict(tot),'missing_gate':'external600 + 15 prior match paths and latest accessible Claude paths, local eight unavailable; strict V5/V6 gate not run','specifications':specs,'instruction':'Only after real receipts pin per-shard strict gate, then combine verified pack receipts and train matched recipes. No technical flag or forged receipts.'}
(out/'MASTER.json').write_text(json.dumps(master,indent=2,sort_keys=True)+'\n')
z=out.with_suffix('.zip');items={str(f.relative_to(out)):f for f in out.rglob('*') if f.is_file()};manifest={n:sha(f) for n,f in items.items()}
with zipfile.ZipFile(z,'x',zipfile.ZIP_DEFLATED,compresslevel=5) as f:
 for n,s in items.items():f.write(s,n)
 f.writestr('MANIFEST-SHA256.json',json.dumps(manifest,sort_keys=True))
with zipfile.ZipFile(z) as f:
 assert set(f.namelist())==set(items)|{'MANIFEST-SHA256.json'}
 for n,h in manifest.items():assert hashlib.sha256(f.read(n)).hexdigest()==h
print(z,sha(z),z.stat().st_size,dict(tot),sha(out/'MASTER.json'))
