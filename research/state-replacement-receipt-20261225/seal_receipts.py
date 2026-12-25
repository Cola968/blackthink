"""Recompute actual local E036 producer/part-to-row receipt from frozen source and executed raw files.
No new label, raw transfer, model/training or gate PASS. This is not retrospective proof of Claude normbig."""
from pathlib import Path
import json,csv,hashlib,collections,numpy as np,chess,sys
P=Path('.').resolve();D=P.parent/'state-replacement-small';B=P.parents[1];S=B/'gen17-night'
sys.path.insert(0,str(B/'bt-feature-audit/h512-ab-match'));from opening_keys import digest
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
def canon_json(r):return json.dumps(r,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()+b'\n'
def seq_digest(rs):h=hashlib.sha256();[h.update(canon_json(r))for r in rs];return h.hexdigest()
expected={'FROZEN.jsonl':'eba42b5248de73044436a2c98ca3732a5ba218826989e0b19e5a760c8af0767b','TRUE20K-QUARANTINE.jsonl':'add8798318c71d5809e59522f2d1654fa4d3939810e83f83a5843cde9d6ed3c4','REPORT.json':'99b758e275d4eb6615fed6d91d424d631f4ca9c3623f7d972a167cb5910349a2','SELECTION.json':'d889760229803cfefe51bd66dc7abcec4081d8b2824e3ef473fb7870fd52f93a','SPLIT-MANIFEST.json':'041a99ae69a95f6e2cf6c85b73c3d25046fcf68cb91d4c0ec76632cb625e1b77','WORKERS.json':'d32d6e5457e9705c1df5d9c6e51ca25cf9215a50a7d81852e9e37dd4046ea645'}
for f,h in expected.items():assert sha(D/f)==h,(f,sha(D/f))
frozen=[json.loads(l)for l in (D/'FROZEN.jsonl').open()];true=[json.loads(l)for l in (D/'TRUE20K-QUARANTINE.jsonl').open()];assert len(frozen)==len(true)==9216
selection=json.load((D/'SELECTION.json').open());report=json.load((D/'REPORT.json').open());workers=json.load((D/'WORKERS.json').open());assert len(workers)==6 and all(w['exit']==0 for w in workers)
source_audit=json.load((S/'REALIZED-V4-INDEPENDENT-AUDIT-V48-20261225.json').open());by_shard=collections.defaultdict(dict)
for r in frozen:
 assert r['network_symmetry_sha256'] not in by_shard[r['source_shard']]
 by_shard[r['source_shard']][r['network_symmetry_sha256']]=r
actual_original={}
for shard,needed in by_shard.items():
 source=S/shard;rec=selection['source_hashes'][shard]
 f=source/'REPORT.json';g=source/'games-complete.jsonl';rows=source/'retained.jsonl'
 assert sha(f)==rec['report_sha256']==source_audit['shards'][shard]['report_sha256']
 rr=json.load(f.open());assert sha(g)==rec['complete_games_sha256']==rr['files']['games-complete.jsonl'];assert sha(rows)==rec['rows_sha256']==rr['files']['retained.jsonl']
 original_games={f'GEN17-SELF-NNUE-{x["seed"]}':x for x in map(json.loads,g.open())}
 found=set()
 for n,l in enumerate(rows.open()):
  q=json.loads(l);k=q['network_symmetry_sha256']
  if k not in needed:continue
  r=needed[k];assert k not in found;found.add(k)
  assert all(q[x]==r[y]for x,y in [('game_id','game_id'),('ply','ply'),('fen','source_row_fen'),('split','original_split'),('phase','phase'),('stm','stm')])
  og=original_games[r['game_id']];assert og['moves'][:r['ply']]==r['history_moves']
  b=chess.Board()
  for u in r['history_moves']:
   m=chess.Move.from_uci(u);assert m in b.legal_moves;b.push(m)
  assert b.fen(en_passant='fen')==r['true_fen']and digest(b)==k
  original_index=dict(pilot_id=r['id'],source_shard=shard,source_row_index=n,source_row_sha256=hashlib.sha256(l.encode()).hexdigest(),original_game_id=q['game_id'],original_ply=q['ply'],canonical_sha256=k,original_source_shard_sha256=rec['rows_sha256'],history_sha256=hashlib.sha256((' '.join(r['history_moves'])).encode()).hexdigest(),true_fen_sha256=hashlib.sha256(r['true_fen'].encode()).hexdigest())
  actual_original[r['id']]=original_index
 assert len(found)==len(needed)
assert len(actual_original)==9216
producer_base=B/'compute-coordinator-20261225/BT-C-001/base';net=B/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink.bnn';assert sha(net)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
producer=dict(pinned_source_commit='39f631be163c849088ffe4aa9b77fdf59b7fd0fe',probe_source_sha256=sha(D/'probe.cpp'),probe_executable_sha256=sha(D/'probe'),linked_libbt_sha256=sha(producer_base/'build/libbt.a'),engine_source_sha256={f:sha(producer_base/'src'/f)for f in ('search.cpp','search.hpp','position.cpp','position.hpp','evaluator.cpp','evaluator.hpp','nnue.cpp','nnue.hpp','movegen.cpp','tt.cpp','see.cpp','eval.cpp')},net_sha256=sha(net),requested_nodes=20000,threads=1,hash_mb=2,profile='PawnHist1 ContHist1 CaptHist1 BadCaptOrder2 IIR1 TTEval2 Razor1 LmrAdapt1 LmrHist1 HistPrune1 FutLmr1; same pinned own_label profile; other defaults',actual_driver='fresh Search(2) each arm, actual SearchResult.nodes not UCI last iteration; true full original history and rule-state arm0, recon arm2',build_flags='-std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread')
producer_sha=hashlib.sha256(canon_json(producer)).hexdigest();parts=[]
for i in range(6):
 p=D/f'worker{i}';pan=p/'PANEL.tsv';raw=p/'RAW.tsv';w=next(x for x in workers if x['worker']==i)
 panel=[l.rstrip('\n').split('\t')for l in pan.open()];allraw=list(csv.DictReader(raw.open(),delimiter='\t'));assert len(allraw)==2*len(panel)
 input_bind=[];output_bind=[];actual_nodes=0
 for n,f in enumerate(panel):
  id=int(f[0]);r=frozen[id];assert id%6==i and f[1:]==[r['true_fen'],r['reconstructed_fen'],' '.join(r['history_moves'])]
  a,c=allraw[2*n:2*n+2];assert int(a['id'])==int(c['id'])==id and a['arm']=='0'and c['arm']=='2'
  assert a['nodes']==c['nodes']=='20000' and a['fresh_tt_mb']==c['fresh_tt_mb']=='2'
  t=true[id];assert t['id']==id and t['actual_nodes_true']==20000 and t['teacher_cp_stm_true']==int(a['score'])and t['teacher_bestmove_true']==a['bestmove'] and not t['training_authorized']and t['wdl_unknown']
  input_bind.append(actual_original[id])
  output_bind.append(dict(id=id,source_row_index=actual_original[id]['source_row_index'],source_shard=r['source_shard'],true20k_cp=int(a['score']),true20k_bestmove=a['bestmove'],true_nodes=int(a['nodes']),recon20k_cp=int(c['score']),recon20k_bestmove=c['bestmove'],recon_nodes=int(c['nodes'])))
  actual_nodes+=int(a['nodes'])+int(c['nodes'])
 part=dict(worker=i,rows=len(panel),actual_nodes=actual_nodes,worker_exit=w['exit'],actual_wall_s=w['wall_s'],panel_sha256=sha(pan),raw_sha256=sha(raw),probe_log_sha256=sha(p/'PROBE.log'),source_binding_sha256=seq_digest(input_bind),actual_output_binding_sha256=seq_digest(output_bind),producer_manifest_sha256=producer_sha)
 assert part['raw_sha256']==report['worker_raw_sha256'][str(i)]
 part['receipt_sha256']=hashlib.sha256(canon_json(part)).hexdigest();parts.append(part)
# Future cache rule: exact equality of producer, input and actual bytes, plus recorded exit and exact nodes.
def reusable(receipt,producer_hash,source_hash,raw_hash,rows):
 return receipt.get('producer_manifest_sha256')==producer_hash and receipt.get('source_binding_sha256')==source_hash and receipt.get('raw_sha256')==raw_hash and receipt.get('rows')==rows and receipt.get('worker_exit')==0 and receipt.get('actual_nodes')==2*20000*rows
p=parts[0];assert reusable(p,producer_sha,p['source_binding_sha256'],p['raw_sha256'],p['rows'])
assert not reusable(p,'0'*64,p['source_binding_sha256'],p['raw_sha256'],p['rows'])
assert not reusable(p,producer_sha,'0'*64,p['raw_sha256'],p['rows'])
assert not reusable(p,producer_sha,p['source_binding_sha256'],'0'*64,p['rows'])
assert not reusable(p,producer_sha,p['source_binding_sha256'],p['raw_sha256'],p['rows']-1)
assert not reusable(dict(p,worker_exit=1),producer_sha,p['source_binding_sha256'],p['raw_sha256'],p['rows'])
assert not reusable(dict(p,actual_nodes=p['actual_nodes']-1),producer_sha,p['source_binding_sha256'],p['raw_sha256'],p['rows'])
receipt=dict(scope='observed actual own E036 source/game/row/producer/worker binding sealed after completed run, no historical Claude data or training gate, local raw only',training_authorized=False,release_approved=False,existing_exact_input_hashes=expected,producer=producer,producer_manifest_sha256=producer_sha,verified_source_rows=len(actual_original),verified_exact_label_pairs=len(true),actual_worker_parts=6,actual_total_nodes=sum(p['actual_nodes']for p in parts),source_index_ordered_sha256=seq_digest([actual_original[i]for i in range(len(frozen))]),parts=parts,reuse_contract_checks=7,missing_exclusions=selection['missing_exclusions'])
assert sum(p['rows']for p in parts)==9216 and receipt['actual_total_nodes']==368640000
(P/'SOURCE-INDEX-LOCAL.jsonl').write_text(''.join(canon_json(actual_original[i]).decode()for i in range(len(frozen))))
(P/'PART-RECEIPTS.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps({k:v for k,v in receipt.items()if k not in ('producer','parts','existing_exact_input_hashes')},indent=2))
