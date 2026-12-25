"""Independent final verification of actual selected rows and immutable local receipt chain. No training release."""
from pathlib import Path
import collections,json,hashlib,sys,numpy as np,chess,csv,tarfile,concurrent.futures,os,time
P=Path(__file__).resolve().parent;B=P.parents[1];S=B/'gen17-night'
sys.path.insert(0,str(B/'bt-feature-audit/h512-ab-match'));from opening_keys import digest
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
def js(r):return json.dumps(r,sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n'
def seq(rs):h=hashlib.sha256();[h.update(js(x).encode())for x in rs];return h.hexdigest()
def shas(s):return hashlib.sha256(s.encode()).hexdigest()
def atomic(p,s):t=p.with_suffix(p.suffix+'.tmp');t.write_text(s);os.replace(t,p)
base=P.parent/'state-replacement-small';old=json.load((base/'SPLIT-MANIFEST.json').open())
prior=json.load((base/'SELECTION.json').open());lists=prior['known_exclusion_lists']
for f,h in lists.items():assert sha(B/f)==h
union=np.unique(np.concatenate([np.fromfile(B/f,'<u8')for f in lists]));assert len(union)==13524635
m=json.load((S/'GEN17-NIGHT-CUMULATIVE-V60.json').open());a=json.load((S/'REALIZED-V4-INDEPENDENT-AUDIT-V48-20261225.json').open());original={j['name']:j for j in m['shards']if j['name']in a['shards']}
def audit(d):
 c=json.load((d/'COMPLETE.json').open());rep=json.load((d/'REPORT.json').open());sel=json.load((d/'SELECTION.json').open())
 assert c['report_sha256']==sha(d/'REPORT.json') and c['archive_sha256']==sha(d/'LOCAL-BACKUP.tar.gz')and c['producer_sha256']==rep['producer_sha256']==shas(js(rep['producer']))
 assert rep['frozen_sha256']==sel['frozen_sha256']==sha(d/'FROZEN.jsonl')and rep['selection_sha256']==sha(d/'SELECTION.json') and rep['output_sha256']==sha(d/'TRUE20K-QUARANTINE.jsonl')
 assert not rep['training_authorized'] and not rep['release_approved']
 fz=list(map(json.loads,(d/'FROZEN.jsonl').open()));out=list(map(json.loads,(d/'TRUE20K-QUARANTINE.jsonl').open()))
 assert len(fz)==rep['selected']==sel['selected_rows'] and len(out)==c['accepted']==rep['accepted']
 assert all(x['id']==i for i,x in enumerate(fz))
 assert len({x['game_id']for x in fz})==len(fz)==len({x['network_symmetry_sha256']for x in fz})
 # Independent rejoin to ORIGINAL indexed rows and full recorded game (hash and full legal replay).
 need=collections.defaultdict(dict)
 for x in fz:
  assert x['source_row_index'] not in need[x['source_shard']];need[x['source_shard']][x['source_row_index']]=x
 plies=0
 for n,selected in need.items():
  g=S/n/'games-complete.jsonl';rows=S/n/'retained.jsonl';report=S/n/'REPORT.json';s=sel['source_hashes'][n]
  assert sha(rows)==s['rows_sha256']==original[n]['retained_sha256']==a['shards'][n]['rows_sha256'];assert sha(report)==s['report_sha256']==a['shards'][n]['report_sha256'];assert sha(g)==s['complete_games_sha256']==json.load(report.open())['files']['games-complete.jsonl']
  games={f'GEN17-SELF-NNUE-{x["seed"]}':x for x in map(json.loads,g.open())};seen=0
  for i,line in enumerate(rows.open()):
   if i not in selected:continue
   x=selected[i];r=json.loads(line);assert shas(line)==x['source_row_sha256'] and x['source_shard_sha256']==s['rows_sha256']
   assert all(x[k]==r[k]for k in ('ply','game_id','network_symmetry_sha256','phase','stm')) and r['split']==x['original_split']=='train_candidate' and x['source_row_fen']==r['fen']
   game=games[x['game_id']];assert shas(js(game))==x['full_game_sha256'] and game['result']==r['game_result_white']!='*' and len(game['moves'])==x['full_game_plies'] and game['moves'][:x['ply']]==x['history_moves']
   b=chess.Board()
   for j,u in enumerate(game['moves']):
    move=chess.Move.from_uci(u);assert b.is_legal(move);b.push(move)
    if j+1==x['ply']:
     assert b.fen(en_passant='fen')==x['true_fen'] and digest(b)==x['network_symmetry_sha256'] and x['source_row_fen'] in (b.fen(en_passant='fen'),b.fen()) and not b.is_repetition(3) and not b.is_game_over(claim_draw=False)
   plies+=len(game['moves']);seen+=1
  assert seen==len(selected)
 # Independently validate every worker input, raw legal best, exact budget and accepted output binding.
 expected={x['id']:x for x in out};seen=set();nodes=0;good=0
 for i in range(6):
  w=d/f'worker{i}';r=json.load((w/'RECEIPT.json').open());frozen=fz[i::6];panel=w/'PANEL.tsv';raw=w/'RAW.tsv'
  assert r==rep['worker_receipts'][i] and r['producer_sha256']==rep['producer_sha256'] and r['worker']==i and r['exit']==0 and r['rows']==len(frozen) and r['panel_sha256']==sha(panel) and r['raw_sha256']==sha(raw) and r['log_sha256']==sha(w/'PROBE.log') and r['input_binding_sha256']==seq(frozen)
  panel_data=[l.rstrip('\n').split('\t')for l in panel.open()];labs=list(csv.DictReader(raw.open(),delimiter='\t'));assert len(panel_data)==len(labs)==len(frozen)
  partgood=[];pnodes=0
  for x,p,z in zip(frozen,panel_data,labs):
   assert p==[str(x['id']),x['true_fen'],x['reconstructed_fen'],' '.join(x['history_moves'])] and z['id']==str(x['id']) and z['arm']=='0' and z['fresh_tt_mb']=='2'
   b=chess.Board(x['true_fen']);legal={v.uci()for v in b.legal_moves};assert z['bestmove']in legal and set(z['legal_moves'].split(','))==legal
   k=int(z['nodes']);assert 0<k<=20000 and int(z['depth'])>0;pnodes+=k
   if k==20000 and abs(int(z['score']))<31872:
    q=expected[x['id']];assert x['id'] not in seen;seen.add(x['id']);assert all(q[k]==v for k,v in x.items()) and q['actual_nodes_true']==20000 and q['teacher_cp_stm_true']==int(z['score']) and q['teacher_bestmove_true']==z['bestmove'] and q['teacher_depth_true']==int(z['depth']) and not q['training_authorized'] and q['wdl_unknown'] and q['producer_sha256']==rep['producer_sha256'];partgood.append(q)
   else:assert x['id']not in expected
  assert pnodes==r['actual_nodes'] and len(partgood)==r['accepted'] and seq(partgood)==r['output_binding_sha256'];nodes+=pnodes;good+=len(partgood)
 assert len(seen)==len(out)==good and nodes==rep['actual_nodes']
 with tarfile.open(d/'LOCAL-BACKUP.tar.gz')as t:
  members=t.getmembers();assert len(members)==28
  for member in members:assert hashlib.file_digest(t.extractfile(member),'sha256').hexdigest()==sha(d/member.name)
 print('independently verified',d.name,good,plies,nodes,flush=True)
 return dict(part=d.name,selected=len(fz),accepted=good,actual_nodes=nodes,full_legal_plies=plies,report_sha256=c['report_sha256'],backup_sha256=c['archive_sha256'],output_sha256=rep['output_sha256'],phase_color=rep['actual_phase_color'],part_wall_s=rep['actual_wall_s'],producer_sha256=rep['producer_sha256'])
def audit_base():
 receipt_dir=P.parent/'state-replacement-receipt'
 assert sha(receipt_dir/'PART-RECEIPTS.json')=='9dd8211dab1dd289b2de1f292eb844bb121a16d42e262f869dc4a65642100d27'
 rec=json.load((receipt_dir/'PART-RECEIPTS.json').open());assert sha(receipt_dir/'SOURCE-INDEX-LOCAL.jsonl')==rec['source_index_ordered_sha256']
 frozen=list(map(json.loads,(base/'FROZEN.jsonl').open()));source_idx=list(map(json.loads,(receipt_dir/'SOURCE-INDEX-LOCAL.jsonl').open()))
 rawall=list(map(json.loads,(base/'TRUE20K-QUARANTINE.jsonl').open()));assert len(frozen)==len(source_idx)==len(rawall)==9216
 needs=collections.defaultdict(dict)
 for x,y,z in zip(frozen,source_idx,rawall):
  assert x['id']==y['pilot_id']==z['id'] and x['game_id']==y['original_game_id']==z['game_id'] and x['network_symmetry_sha256']==y['canonical_sha256']==z['network_symmetry_sha256'] and x['source_shard']==y['source_shard']
  assert x['ply']==y['original_ply'] and y['history_sha256']==shas(' '.join(x['history_moves'])) and y['true_fen_sha256']==shas(x['true_fen']) and z['actual_nodes_true']==20000 and not z['training_authorized']
  assert y['source_row_index'] not in needs[x['source_shard']];needs[x['source_shard']][y['source_row_index']]=(x,y)
 plies=0
 for n,selected in needs.items():
  g=S/n/'games-complete.jsonl';rows=S/n/'retained.jsonl';report=S/n/'REPORT.json';s=prior['source_hashes'][n]
  assert sha(rows)==s['rows_sha256']==original[n]['retained_sha256']==a['shards'][n]['rows_sha256'];assert sha(report)==s['report_sha256']==a['shards'][n]['report_sha256'];assert sha(g)==s['complete_games_sha256']==json.load(report.open())['files']['games-complete.jsonl']
  games={f'GEN17-SELF-NNUE-{x["seed"]}':x for x in map(json.loads,g.open())};seen=0
  for i,line in enumerate(rows.open()):
   if i not in selected:continue
   x,y=selected[i];r=json.loads(line);assert shas(line)==y['source_row_sha256'] and y['original_source_shard_sha256']==s['rows_sha256']
   assert all(x[k]==r[k]for k in ('ply','game_id','network_symmetry_sha256','phase','stm')) and r['split']==x['original_split'] and x['source_row_fen']==r['fen']
   game=games[x['game_id']];assert game['result']==r['game_result_white']!='*' and game['moves'][:x['ply']]==x['history_moves']
   b=chess.Board()
   for j,u in enumerate(game['moves']):
    mv=chess.Move.from_uci(u);assert b.is_legal(mv);b.push(mv)
    if j+1==x['ply']:assert b.fen(en_passant='fen')==x['true_fen']and digest(b)==x['network_symmetry_sha256']
   plies+=len(game['moves']);seen+=1
  assert seen==len(selected)
 for p in rec['parts']:
  w=base/f'worker{p["worker"]}';assert p['panel_sha256']==sha(w/'PANEL.tsv')and p['raw_sha256']==sha(w/'RAW.tsv')and p['probe_log_sha256']==sha(w/'PROBE.log')and p['worker_exit']==0
 print('independently verified E036 full original game histories',len(frozen),plies,flush=True)
 return {'verified_train':8192,'verified_devval':1024,'full_legal_plies':plies,'actual_part_receipt_sha256':sha(receipt_dir/'PART-RECEIPTS.json')}
if __name__=='__main__':
 t=time.monotonic();parts=sorted(p for p in P.glob('part-*')if (p/'COMPLETE.json').exists())
 # Every selected (even not accepted) game/canonical excluded against ALL prior technical and preceding parts.
 excluded=dict(prior['prior_technical_receipts']);excluded['day25-expansion/state-replacement-small/FROZEN.jsonl']='eba42b5248de73044436a2c98ca3732a5ba218826989e0b19e5a760c8af0767b';excluded['day25-expansion/state-aliasing/FROZEN.jsonl']='3965684cec82089594cddef895f8d162e4fb572a92ed8cf98d773097b1196074'
 games=set();keys=set()
 for f,h in excluded.items():
  assert sha(B/f)==h
  for r in map(json.loads,(B/f).open()):games.add(r['game_id']);keys.add(r['network_symmetry_sha256'])
 base_n={}
 for sp in ('train_candidate','devval'):
  f=base/f'{sp}-TRUE20K-QUARANTINE.jsonl';assert sha(f)==old['splits'][sp]['split_file_sha256'];rs=list(map(json.loads,f.open()));assert len(rs)==old['splits'][sp]['count'];base_n[sp]=rs
 assert not {x['game_id']for x in base_n['train_candidate']}&{x['game_id']for x in base_n['devval']} and not {x['network_symmetry_sha256']for x in base_n['train_candidate']}&{x['network_symmetry_sha256']for x in base_n['devval']}
 cp_stats=collections.Counter();phase=collections.Counter();color=collections.Counter();actual_new=0;ordered=hashlib.sha256()
 for d in parts:
  for r in map(json.loads,(d/'FROZEN.jsonl').open()):
   k=r['network_symmetry_sha256'];g=r['game_id'];assert k not in keys and g not in games;keys.add(k);games.add(g);v=np.uint64(int.from_bytes(bytes.fromhex(k)[:8],'little'));i=np.searchsorted(union,v);assert i==len(union)or union[i]!=v
  for r in map(json.loads,(d/'TRUE20K-QUARANTINE.jsonl').open()):
   assert r['original_split']=='train_candidate' and not r['training_authorized'];actual_new+=1;ordered.update((r['game_id']+' '+r['network_symmetry_sha256']+' '+str(r['teacher_cp_stm_true'])+'\n').encode());cp_stats[str(min(1000,abs(r['teacher_cp_stm_true']))//100*100)]+=1;phase[r['phase']]+=1;color[r['stm']]+=1
 with concurrent.futures.ProcessPoolExecutor(max_workers=6)as x:
  base_future=x.submit(audit_base);result=list(x.map(audit,parts));base_receipt=base_future.result()
 assert sum(r['accepted']for r in result)==actual_new
 for r in base_n['train_candidate']:phase[r['phase']]+=1;color[r['stm']]+=1
 total=actual_new+len(base_n['train_candidate'])
 report=dict(scope='independent actual local source/game/full replay/row/raw-worker/backup/union audit; not training release',training_authorized=False,release_approved=False,base_E036_full_replay_receipt=base_receipt,existing_E036_train=len(base_n['train_candidate']),existing_E036_devval_separate=len(base_n['devval']),verified_new_train=actual_new,verified_total_train=total,target=100000,target_met=total==100000,actual_new_teacher_nodes=sum(r['actual_nodes']for r in result),actual_new_complete_game_plies=sum(r['full_legal_plies']for r in result),total_part_wall_s=sum(r['part_wall_s']for r in result),all_selected_game_and_symmetry_unique=True,known_exclusion_hits=0,prior_technical_and_devval_overlap=0,known_union_count=len(union),missing_exclusions=prior['missing_exclusions'],phase_counts=dict(phase),stm_counts=dict(color),new_abs_cp_bins=dict(cp_stats),ordered_new_identity_label_sha256=ordered.hexdigest(),parts=result,audit_wall_s=time.monotonic()-t)
 atomic(P/'FINAL-AUDIT.json',js(report)); print('FINAL',total,actual_new,report['phase_counts'],report['actual_new_teacher_nodes'],report['audit_wall_s'],flush=True)
