from pathlib import Path
import chess,csv,json,statistics,collections,hashlib,numpy as np
P=Path('.');rows=[json.loads(l)for l in P.joinpath('FROZEN.jsonl').open()];raw=list(csv.DictReader(P.joinpath('RAW.tsv').open(),delimiter='\t'));assert len(raw)==3*len(rows)
data=[]
for i,r in enumerate(rows):
 a=raw[3*i:3*i+3];assert all(int(z['id'])==i and int(z['arm'])==j and int(z['fresh_tt_mb'])==2 for j,z in enumerate(a))
 board=chess.Board()
 for u in r['history_moves']:m=chess.Move.from_uci(u);assert m in board.legal_moves;board.push(m)
 assert board.fen(en_passant='fen')==r['true_fen']
 rec=chess.Board(r['reconstructed_fen'])
 legal=[{m.uci()for m in b.legal_moves}for b in (board,board,rec)]
 for j,z in enumerate(a):
  assert set(z['legal_moves'].split(','))==legal[j] and z['bestmove'] in legal[j] and 0<int(z['nodes'])<=20000
 cp=[int(z['score'])for z in a];moves=[z['bestmove']for z in a];nodes=[int(z['nodes'])for z in a];mate=[abs(x)>=31872 for x in cp];exact=all(n==20000 for n in nodes)
 data.append(dict(id=i,group=r['group'],flags=r['flags'],cp=cp,moves=moves,nodes=nodes,mate=mate,all_exact=exact,reconstructed_best_illegal_true=moves[2] not in legal[0],true_best_illegal_reconstructed=moves[0]not in legal[2],legal_set_changed=legal[0]!=legal[2]))
def summary(a):
 out={'positions':len(a),'nodes':sum(sum(x['nodes'])for x in a),'all_exact':sum(x['all_exact']for x in a),'reconstructed_best_illegal_true':sum(x['reconstructed_best_illegal_true']for x in a),'true_best_illegal_reconstructed':sum(x['true_best_illegal_reconstructed']for x in a),'legal_set_changed':sum(x['legal_set_changed']for x in a),'comparisons':{}}
 for n,i,j in [('history_only',0,1),('rule_state_only_no_history',1,2),('combined',0,2)]:
  y=[x for x in a if x['all_exact']and not x['mate'][i]and not x['mate'][j]];delta=np.array([x['cp'][j]-x['cp'][i]for x in y])
  v={'nonmate_exact_pairs':len(y),'bestmove_changed_all':sum(x['moves'][i]!=x['moves'][j]for x in a),'mate_status_changed_all':sum(x['mate'][i]!=x['mate'][j]for x in a)}
  if len(y):v.update(cp_mae=float(np.mean(abs(delta))),mean_signed_cp=float(np.mean(delta)),max_abs_cp=int(max(abs(delta))),abs_ge100=int((abs(delta)>=100).sum()))
  if len(y)>1:
   rng=np.random.default_rng(202612251719);ix=rng.integers(0,len(y),(4000,len(y)));v['cp_mae_descriptive_bootstrap95']=np.quantile(abs(delta[ix]).mean(axis=1),[.025,.975]).tolist()
  out['comparisons'][n]=v
 return out
groups={g:summary([x for x in data if x['group']==g])for g in sorted({x['group']for x in data})};groups['all_selected']=summary(data)
receipt=json.load(P.joinpath('SELECTION.json').open())
report=dict(scope='new actual 20k technical teacher repair comparison from own complete legal games, enriched stress strata not population prevalence, no training release',training_authorized=False,net_sha256='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96',source_commit='39f631be163c849088ffe4aa9b77fdf59b7fd0fe',actual_searches=len(raw),actual_nodes=sum(int(z['nodes'])for z in raw),all_exact_rows=sum(x['all_exact']for x in data),selection=receipt,groups=groups,raw_sha256=hashlib.file_digest(P.joinpath('RAW.tsv').open('rb'),'sha256').hexdigest())
P.joinpath('DETAILS.json').write_text(json.dumps(data,indent=2)+'\n');P.joinpath('REPORT.json').write_text(json.dumps(report,indent=2)+'\n')
for k,v in groups.items():print(k,v)
