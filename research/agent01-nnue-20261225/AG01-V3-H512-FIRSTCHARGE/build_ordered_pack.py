"""Lease-gated read-only source → new ordered pack. Never repack or re-label a record."""
from pathlib import Path
import argparse,collections,hashlib,json,os,datetime,shutil
from night_plan import sha,need,digest,plan,validate_contract,GEN13
from run_night_train import check_live,verify_pack_meta

def readj(p):return [json.loads(l)for l in Path(p).open()]
def read(p):return json.loads(Path(p).read_text())
def rb(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()+b'\n'
def source_records(src,manifest,rows):
 m=manifest;need(m.get('format')=='BTDATA1' and m.get('record_bytes')==32 and m.get('research_only')is True and m.get('production_gate_approved')is False and m.get('champion_approved')is False and m.get('dedup')=='network' and m.get('teacher_gen13_sha256')==GEN13 and m.get('teacher_nodes')==20000 and m.get('source_scope')=='V3_NORMAL','source pack scope')
 files=m['files'];names=set();mapping={};counts=collections.Counter();rowmap={r['record_sha256']:r for r in rows if r['split']!='test'};need(len(rowmap)==sum(r['split']!='test' for r in rows),'duplicate row digest')
 for f in files:
  name=f['file'];split=f['split'];n=f['rows'];need(Path(name).name==name and name.startswith(split+'-') and name not in names and split in ('train','validation') and type(n)is int and n>0,'unsafe shard metadata');names.add(name);p=src/name;need(p.is_file()and not p.is_symlink() and p.stat().st_size==32*n and sha(p)==f['sha256'],'source shard changed');data=p.read_bytes()
  for off in range(0,len(data),32):
   b=data[off:off+32];h=rb(b);r=rowmap.get(h);need(r is not None and h not in mapping and r['split']==split and r['game_index']==int.from_bytes(b[28:32],'little'),'raw byte/row binding mismatch');mapping[h]=b;counts[split]+=1
 need(set(mapping)==set(rowmap) and dict(counts)==m['rows'] and names=={p.name for p in src.glob('*.btd')},'source record set/count mismatch');return mapping

def reorder(mapping,p):
 result={}
 for split,k in (('train','full'),('validation','common_dev')):
  x=p[k];hashes=x['ordered_record_sha256'];gids=x['ordered_game_indices'];need(len(hashes)==len(gids)==x['rows'] and len(set(hashes))==x['rows'],'plan row uniqueness');data=[]
  for h,g in zip(hashes,gids):
   need(h in mapping and int.from_bytes(mapping[h][28:32],'little')==g,'missing planned record');data.append(mapping[h])
  result[split]=b''.join(data)
 return result

def main():
 p=argparse.ArgumentParser();
 for name in ('source-pack','source-gate','label-gate','test-receipt','dev-reference-receipt','admission-review','gate','rows','plan','lease','out'):
  p.add_argument('--'+name,required=True,type=Path)
 p.add_argument('--lease-sha',required=True);a=p.parse_args();L=read(a.lease);check=lambda:check_live(L,a.lease,a.lease_sha);check();G=read(a.gate);validate_contract(G,False);P=read(a.plan);need(G['source_scope']=='V3_NORMAL' and G['teacher_nodes']==20000,'V3 only')
 need(sha(a.gate)==P['gate_sha256'] and sha(a.rows)==P['rows_sha256']==G['rows_sha256'],'immutable plan/gate mismatch');rows=readj(a.rows);need({k:v for k,v in P.items()if k not in ('gate_sha256','rows_sha256')}==plan(rows,G,False),'recomputed plan differs')
 for path,k in ((a.source_gate,'source_gate_sha256'),(a.label_gate,'label_gate_sha256'),(a.test_receipt,'new_test_receipt_sha256'),(a.dev_reference_receipt,'new_dev_reference_receipt_sha256'),(a.admission_review,'admission_review_sha256')):need(sha(path)==G[k],'receipt hash mismatch '+k)
 A=read(a.admission_review);need(A.get('schema')=='AG05_AG07_COORDINATOR_V3_ADMISSION_V1' and A.get('research_training_authorized')is True and A.get('source_run')==G['source_run'] and A.get('source_verify_sha256')==sha(a.source_gate) and A.get('label_verify_sha256')==sha(a.label_gate) and A.get('devref_verify_sha256')==sha(a.dev_reference_receipt),'actual admission review missing')
 V=read(a.label_gate);D=read(a.dev_reference_receipt);need(V.get('independent_replay')is True and V.get('status')=='LABEL_PACK_REVIEW_PENDING' and D.get('independent_replay')is True and D.get('status')=='DEV_REFERENCE_REVIEW_PENDING' and D.get('label_verify_sha256')==sha(a.label_gate),'independent receipts missing');src=a.source_pack.resolve(strict=True);m=read(src/'manifest.json');need(sha(src/'manifest.json')==V['manifest_sha256'] and sha(src/'ROW-BINDINGS.jsonl')==V['row_bindings_sha256'] and sha(src/'FULL-HISTORY.jsonl')==V['full_history_sha256'] and sha(src/'TEST-METADATA.jsonl')==V['test_receipt_sha256'],'original artifact hash mismatch');need(m['source_run']==G['source_run'],'original source run differs')
 expected=dict(schema='BT-NIGHT-H512-PACK-LEASE-v1',agent_id='BT-AG01',coordinator='Ram Dotman',research_pack_authorized=True,research_training_authorized=False,production_approved=False,champion_approved=False,budget_eur=0,local_only=True,threads=1,plan_sha256=sha(a.plan),gate_sha256=sha(a.gate),source_manifest_sha256=sha(src/'manifest.json'),out=str(a.out.resolve()));need(all(L.get(k)==v for k,v in expected.items()) and L.get('run_id') and L.get('machine_lease_id'),'exclusive pack lease missing')
 original=readj(src/'ROW-BINDINGS.jsonl');need(all(r['independently_released'] is False for r in original),'source admission mutation');need(rows==[{**r,'independently_released':True} for r in original],'admitted rows differ beyond release flag');mapping=source_records(src,m,rows);data=reorder(mapping,P)
 histories={r['id']:r for r in readj(src/'FULL-HISTORY.jsonl')};meta={r['id']:r for r in rows};fens=[]
 for id in P['common_dev']['ordered_ids'][:16]:
  h=histories[id];r=meta[id];need(h['split']=='validation' and h['game_sha256']==r['game_id'] and h['game_index']==r['game_index'] and h['canonical_sha256']==r['canonical_id'] and h['true_fen'].count(' ')==5,'FEN proof identity differs');fens.append({'id':id,'fen':h['true_fen']})
 # Original pack remains immutable; no test records written; new directory cannot already exist.
 out=a.out.resolve();need(not out.exists() and out.parent.is_dir() and not out.parent.is_symlink() and out!=src and not out.is_relative_to(src),'isolated new output required');check();st=os.statvfs(out.parent);floor=L.get('minimum_free_after_bytes');need(type(floor)is int and floor>=2*1024**3 and st.f_bavail*st.f_frsize>=floor+sum(map(len,data.values()))+2**20,'storage lease floor')
 out.mkdir(mode=0o700,exist_ok=False)
 files=[]
 def put(name,b):
  check();q=out/name
  with q.open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
  need(sha(q)==rb(b),'pack write readback mismatch');return q
 for split,b in data.items():
  name=split+'-000.btd';q=put(name,b);files.append(dict(file=name,split=split,rows=len(b)//32,sha256=sha(q)))
 manifest={**m,'files':files,'rows':{k:len(v)//32 for k,v in data.items()},'plan_sha256':sha(a.plan),'source_manifest_sha256':V['manifest_sha256'],'row_bindings_sha256':V['row_bindings_sha256'],'admission_review_sha256':sha(a.admission_review),'source_artifacts_immutable':True};mp=put('manifest.json',canonical(manifest));fp=put('FENS.json',canonical(fens));verify_pack_meta(out,P['full'],P['common_dev'],G,sha(a.plan),sha(mp));check();receipt={'schema':'BT-NIGHT-H512-ORDERED-PACK-RECEIPT-v1','plan_sha256':sha(a.plan),'gate_sha256':sha(a.gate),'pack_manifest_sha256':sha(mp),'fens_sha256':sha(fp),'source_manifest_sha256':V['manifest_sha256'],'rows':manifest['rows'],'source_immutable':True,'training_executed':False,'run_id':L['run_id']};put('PACK-RECEIPT.json',canonical(receipt));fd=os.open(out,os.O_RDONLY);os.fsync(fd);os.close(fd);print(json.dumps(receipt,sort_keys=True))
if __name__=='__main__':main()
