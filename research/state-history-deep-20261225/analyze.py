from pathlib import Path
import json,csv,hashlib,statistics,collections,numpy as np,chess
P=Path('.').resolve();D=P.parent/'state-history-pilot'
sha=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
assert sha(P/'PANEL.tsv')==sha(D/'PANEL.tsv')=='e29a533e3d5d317629542ca33914cf68e0f21b25afea90f8efc40d4b579a1cc5'
assert sha(D/'FROZEN.jsonl')=='3b9e3564b2bfd103cda67b2aa3d2b31b04bffba56344541fb0f2dcb330900e21'
rows=[json.loads(l)for l in (D/'FROZEN.jsonl').open()];base=json.load((D/'DETAILS.json').open())
raw=list(csv.DictReader((P/'RAW.tsv').open(),delimiter='\t'));assert len(raw)==len(rows)*2
rec=[]
for i,r in enumerate(rows):
 a=raw[2*i:2*i+2];b=chess.Board(r['true_fen']);legal={m.uci()for m in b.legal_moves}
 for j,z in enumerate(a):
  budget=(80000,160000)[j];assert int(z['id'])==i and int(z['budget'])==budget and 0<int(z['nodes'])<=budget and set(z['legal_moves'].split(','))==legal and z['bestmove']in legal
 d=base[i];assert d['id']==i and d['all_exact'];rec.append(dict(id=i,group=r['group'],cp20=d['cp'],moves20=d['moves'],cp_deep=[int(z['score'])for z in a],moves_deep=[z['bestmove']for z in a],nodes_deep=[int(z['nodes'])for z in a]))
def summary(a):
 out={'rows':len(a),'groups':{}}
 for j,budget in enumerate((80000,160000)):
  use=[x for x in a if x['nodes_deep'][j]==budget and abs(x['cp_deep'][j])<31872 and all(abs(v)<31872 for v in x['cp20'])]
  v=dict(common_exact_nonmate=len(use),all_ref_exact=sum(x['nodes_deep'][j]==budget for x in a),ref_mate=sum(abs(x['cp_deep'][j])>=31872 for x in a),nodes=sum(x['nodes_deep'][j]for x in a))
  if use:
   y=np.array([x['cp_deep'][j]for x in use]);c=np.array([x['cp20']for x in use]);abs_err=abs(c-y[:,None]);rng=np.random.default_rng(202612251727+j);ix=rng.integers(0,len(use),(5000,len(use)));delta=abs_err[:,2]-abs_err[:,0];h=abs_err[:,1]-abs_err[:,0]
   v.update(cp_mae_A_true=float(abs_err[:,0].mean()),cp_mae_B_nohist=float(abs_err[:,1].mean()),cp_mae_C_recon=float(abs_err[:,2].mean()),delta_C_minus_A=float(delta.mean()),delta_C_minus_A_ci=np.quantile(delta[ix].mean(axis=1),[.025,.975]).tolist(),delta_B_minus_A=float(h.mean()),delta_B_minus_A_ci=np.quantile(h[ix].mean(axis=1),[.025,.975]).tolist(),bestmove_disagreement=[sum(x['moves20'][k]!=x['moves_deep'][j]for x in use)for k in range(3)])
  out['groups'][str(budget)]=v
 return out
groups={g:summary([x for x in rec if x['group']==g])for g in sorted({x['group']for x in rec})};groups['all_selected']=summary(rec)
report=dict(scope='same already frozen 288 stress positions, actual deeper own Gen13 search reference with full history; same-engine reference correlated, not ground truth or Elo; no training/transfer',training_authorized=False,source_frozen_sha256=sha(D/'FROZEN.jsonl'),raw_sha256=sha(P/'RAW.tsv'),actual_searches=len(raw),actual_nodes=sum(int(z['nodes'])for z in raw),groups=groups)
(P/'DETAILS.json').write_text(json.dumps(rec,indent=2)+'\n');(P/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n')
for k,v in groups.items():print(k,v)
