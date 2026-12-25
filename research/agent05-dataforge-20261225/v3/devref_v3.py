#!/usr/bin/env python3
"""Independent 200k dev-only V3 reference; never labels training/test or authorizes training."""
import argparse,collections,csv,hashlib,io,json,os,subprocess,time
from pathlib import Path
import label_v3 as l
NODES=200000;BATCH=32;RUN='AG05-V3-NORMAL-DEVREF200K-20261225'
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--mode',choices=('execute','verify','preflight'),default='preflight');p.add_argument('--label-verify',type=Path);p.add_argument('--label-verify-sha');p.add_argument('--review',type=Path);p.add_argument('--lease');a=p.parse_args();root=a.root.resolve(strict=True);src=root/'day25-expansion/agent05-v3-normal-20k';out=root/'day25-expansion/agent05-v3-normal-devref200k'
 if a.mode=='preflight':print(json.dumps(l.preflight(root)));return
 l.need(a.mode=='verify' or bool(a.lease),'deep dev-only exclusive lease required');l.need(a.label_verify and a.review and l.sha(a.label_verify)==a.label_verify_sha,'independent label verify receipt SHA');r=json.loads(a.label_verify.read_text())
 l.need(r['independent_replay']is True and r['status']=='LABEL_PACK_REVIEW_PENDING' and r['run']==l.RUN and r['training_authorized']is False,'independent label pack pass required')
 gate=json.loads((src/'LABEL-GATE-PRE-ADMISSION.json').read_text());l.need(all(r.get(k)==v for k,v in gate.items()),'label receipt mismatch')
 for name,key in [('FULL-HISTORY.jsonl','full_history_sha256'),('ROW-BINDINGS.jsonl','row_bindings_sha256'),('DEV-REFERENCE-PLAN.jsonl','new_dev_reference_plan_sha256'),('manifest.json','manifest_sha256'),('TEST-METADATA.jsonl','test_receipt_sha256')]:l.need(l.sha(src/name)==gate[key],'label artifact mismatch')
 expected={'schema':'AG05_AG07_V3_DEVREF200K_REVIEW_V1','run':RUN,'label_verify_sha256':a.label_verify_sha,'driver_sha256':l.sha(Path(__file__)),'teacher_nodes':NODES,'teacher_gen13_sha256':l.GEN13,'dev_reference_plan_sha256':gate['new_dev_reference_plan_sha256'],'dev_only_authorized':True,'training_authorized':False};l.need(json.loads(a.review.read_text())==expected,'separate exact dev-only review required')
 for name,d in l.PINS.items():l.need(l.sha(root/name)==d,'pin mismatch')
 import chess
 from sys import path;path.insert(0,str(root/'bt-feature-audit/h512-ab-match'));from opening_keys import digest
 histories={q['id']:q for q in l.readj(src/'FULL-HISTORY.jsonl')};bindings=l.readj(src/'ROW-BINDINGS.jsonl');traingames={q['game_id']for q in bindings if q['split']=='train'};testgames={q['game_id']for q in bindings if q['split']=='test'};plan=l.readj(src/'DEV-REFERENCE-PLAN.jsonl');rows=[];games=set()
 for q in plan:
  if q['id']not in histories:continue # fixed plan only, never replace dropped 20k rows
  h=histories[q['id']];l.need(h['split']=='validation' and h['game_sha256']==q['game_id'] and h['history_sha256']==q['history_sha256'] and q['game_id']not in games|traingames|testgames,'dev-only game leakage');games.add(q['game_id']);b=chess.Board()
  for u in h['history_moves']:b.push_uci(u)
  l.need(b.fen(en_passant='fen')==h['true_fen'] and digest(b)==h['canonical_sha256'] and l.h(l.canon(h['history_moves']))==h['history_sha256'],'exact dev history mismatch');rows.append(h)
 l.need(len(rows)>=512 and len(rows)<=768,'independent reference candidate count');l.need(a.mode=='verify' or l.preflight(root)['ok'],'storage gate')
 if a.mode=='execute' and not out.exists():out.mkdir(mode=0o700)
 l.need(out.is_dir()and not out.is_symlink()and not any(f.name.startswith('.pending-')for f in out.iterdir()),'isolated/no partial path')
 def immutable(name,buf):
  f=out/name;l.need(not f.is_symlink(),'symlink')
  if f.exists():l.need(f.read_bytes()==buf,'immutable mismatch '+name);return
  l.need(a.mode=='execute'and l.preflight(out,sum(p.stat().st_size for p in out.iterdir()if p.is_file()),len(buf))['ok'],'disk/write mode');tmp=out/('.pending-'+name)
  with tmp.open('xb')as z:z.write(buf);z.flush();os.fsync(z.fileno())
  l.need(tmp.read_bytes()==buf,'write readback');os.link(tmp,f);tmp.unlink();fd=os.open(out,os.O_RDONLY);os.fsync(fd);os.close(fd)
 immutable('CONTRACT.json',l.canon(dict(run=RUN,teacher_nodes=NODES,teacher_gen13_sha256=l.GEN13,review_sha256=l.sha(a.review),label_verify_sha256=a.label_verify_sha,plan_sha256=gate['new_dev_reference_plan_sha256'],candidate_count=len(rows),whole_game_disjoint=True,training_authorized=False))+b'\n')
 cmd=[str(root/'gen17-night/deep_teacher_history'),str(root/'gen17-recovery/gen13-c0.bnn'),str(NODES)];expected_files={f'RAW-{b:06d}.json'for b in range(0,len(rows),BATCH)};l.need(all(p.name in expected_files for p in out.glob('RAW-*.json')),'unexpected raw batch');outrows=[];reject=collections.Counter();nodes=0;missing=False;t=time.monotonic()
 for b in range(0,len(rows),BATCH):
  sub=list(enumerate(rows[b:b+BATCH],b));inp=''.join(str(i)+' '+' '.join(q['history_moves'])+'\n'for i,q in sub).encode();name=f'RAW-{b:06d}.json';f=out/name
  if f.exists():
   l.need(not missing,'noncontiguous raw batch');rec=json.loads(f.read_text());raw=rec['stdout_utf8'].encode();err=rec['stderr_utf8'].encode();l.need(rec['batch']==b and rec['cmd']==cmd and rec['input_sha256']==l.h(inp) and rec['raw_sha256']==l.h(raw) and rec['stderr_sha256']==l.h(err)and rec['exit']==0,'raw receipt mismatch')
  else:
   missing=True;l.need(a.mode=='execute'and time.monotonic()-t<3600 and l.preflight(out,sum(p.stat().st_size for p in out.iterdir()if p.is_file()),2**20)['ok'],'lease/time/storage gate');s=subprocess.run(cmd,input=inp,capture_output=True,timeout=240,env={**os.environ,'OMP_NUM_THREADS':'1'});l.need(s.returncode==0 and len(s.stdout)<=2**20 and len(s.stderr)<=65536,'systemic teacher failure');raw=s.stdout;err=s.stderr;rec=dict(batch=b,cmd=cmd,input_sha256=l.h(inp),raw_sha256=l.h(raw),stderr_sha256=l.h(err),stdout_utf8=raw.decode(),stderr_utf8=err.decode(),exit=s.returncode)
  actual=list(csv.DictReader(io.StringIO(raw.decode()),delimiter='\t'));l.need(len(actual)==len(sub),'teacher rows')
  for (i,q),z in zip(sub,actual):
   n=int(z['actual_nodes']);d=int(z['depth']);cp=int(z['score']);l.need(int(z['position'])==i and 0<n<=NODES and d>=0 and int(z['search_ns'])>=0 and chess.Move.from_uci(z['bestmove'])in chess.Board(q['true_fen']).legal_moves,'teacher telemetry/move');nodes+=n
   if n!=NODES or d<2:reject['nonexact_or_depth']+=1;continue
   if abs(cp)>=31872:reject['mate']+=1;continue
   outrows.append(dict(id=q['id'],game_id=q['game_sha256'],fen=q['true_fen'],cp=cp,actual_nodes=NODES,label_exact=True))
  immutable(name,l.canon(rec)+b'\n')
 l.need(nodes<=len(rows)*NODES and len(outrows)+sum(reject.values())==len(rows),'node/rejection accounting');immutable('DEV-REFERENCE.jsonl',l.jl(outrows));receipt=dict(scope='independent_dev_reference',run=RUN,teacher_nodes=NODES,teacher_gen13_sha256=l.GEN13,data_sha256=l.sha(out/'DEV-REFERENCE.jsonl'),whole_game_disjoint=True,status='DEV_REFERENCE_REVIEW_PENDING'if len(outrows)>=512 else 'DEV_REFERENCE_BLOCK',rows=len(outrows),actual_nodes=nodes,excluded=dict(reject),label_verify_sha256=a.label_verify_sha,training_authorized=False);immutable('DEV-REFERENCE-RECEIPT.json',l.canon(receipt)+b'\n');print(json.dumps(dict(receipt,independent_replay=a.mode=='verify'),sort_keys=True))
if __name__=='__main__':main()
