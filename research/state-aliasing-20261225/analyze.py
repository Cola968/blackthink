from pathlib import Path
import json,csv,hashlib,statistics,collections,numpy as np,chess,sys
P=Path('.').resolve();B=P.parents[1];sys.path.insert(0,str(B/'bt-feature-audit/h512-ab-match'));from opening_keys import digest,key
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
rows=[json.loads(l)for l in (P/'FROZEN.jsonl').open()];raw=list(csv.DictReader((P/'RAW.tsv').open(),delimiter='\t'));assert len(raw)==len(rows)*4
rec=[]
for i,r in enumerate(rows):
 a=raw[4*i:4*i+4];b=chess.Board();got={}
 for j,u in enumerate(r['history_moves']):
  if j==r['earlier_ply']:got[0]=b.copy()
  mv=chess.Move.from_uci(u);assert mv in b.legal_moves;b.push(mv)
 got[1]=b;assert got[0].fen(en_passant='fen')==r['earlier_fen']and got[1].fen(en_passant='fen')==r['later_fen']
 assert key(got[0])==key(got[1])and digest(got[0])==digest(got[1])==r['network_symmetry_sha256']
 z=dict(id=i,group=r['group'],cp={},moves={},nodes={},legal_set_changed={m.uci()for m in got[0].legal_moves}!={m.uci()for m in got[1].legal_moves})
 for j,q in enumerate(a):
  arm=j//2;budget=(20000,100000)[j%2];assert int(q['id'])==i and int(q['arm'])==arm and int(q['budget'])==budget and 0<int(q['nodes'])<=budget
  legal={m.uci()for m in got[arm].legal_moves};assert set(q['legal_moves'].split(','))==legal and q['bestmove']in legal
  for k,x in [('cp',int(q['score'])),('moves',q['bestmove']),('nodes',int(q['nodes']))]:z[k].setdefault(str(budget),[]).append(x)
 rec.append(z)
def summary(a):
 out={'pairs':len(a),'legal_set_changed':sum(x['legal_set_changed']for x in a),'budgets':{}}
 for n in ('20000','100000'):
  use=[x for x in a if all(v==int(n)for v in x['nodes'][n])and all(abs(v)<31872 for v in x['cp'][n])]
  delta=np.array([x['cp'][n][1]-x['cp'][n][0]for x in use]);v=dict(common_exact_nonmate=len(delta),actual_nodes=sum(sum(x['nodes'][n])for x in a),bestmove_changed=sum(x['moves'][n][0]!=x['moves'][n][1]for x in a))
  if len(delta):
   v.update(cp_mae=float(np.mean(abs(delta))),mean_signed_cp=float(np.mean(delta)),max_abs_cp=int(max(abs(delta))),abs_ge100=int((abs(delta)>=100).sum()))
   if len(delta)>1:
    ix=np.random.default_rng(202612251738).integers(0,len(delta),(4000,len(delta)));v['cp_mae_ci']=np.quantile(abs(delta[ix]).mean(axis=1),[.025,.975]).tolist()
  out['budgets'][n]=v
 return out
groups={g:summary([x for x in rec if x['group']==g])for g in sorted({x['group']for x in rec})};groups['all_selected']=summary(rec)
report=dict(scope='actual true-vs-true same exact network-visible board and side with observed distinct rule/history states, same engine; stress diagnostic no training or prevalence',training_authorized=False,selection=json.load((P/'SELECTION.json').open()),groups=groups,actual_searches=len(raw),actual_nodes=sum(int(z['nodes'])for z in raw),raw_sha256=sha(P/'RAW.tsv'))
(P/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n');(P/'DETAILS.json').write_text(json.dumps(rec,indent=2)+'\n')
print(groups)
