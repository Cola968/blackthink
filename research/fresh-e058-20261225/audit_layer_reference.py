"""Existing actual E055 correlated 200k dev-reference, compare E058 layer LR2x vs matched E051 uniform. No search or training."""
from pathlib import Path
import hashlib,json,numpy as np,sys,csv,collections
P=Path(__file__).resolve().parent;D=P.parent;B=P.parents[2]
sys.path.insert(0,str(P/'tools'));import nnue_export as ex
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
rdir=D/'dev-reference';ref=json.load((rdir/'REPORT.json').open());assert sha(rdir/'REPORT.json')=='7ff3fc3ce892f24dc7b30e1d120eafcd9f3562f0c749981fff42b808481203d1'
rows=[r for r in map(json.loads,(D/'MATCHED-ROWS.jsonl').open())if r['split']=='validation'];assert len(rows)==499
root=P/'RESEARCH-ONLY-E058-runs';rr=json.load((root/'RESULT.json').open());assert sha(root/'RESULT.json')=='886b0fff55c2cbf6c81738eebcd933c221a90dd63b2a64efe765a42548117fd4'
models={}
for r in rr['results']:
 c=Path(r['control_bnn']);x=root/r['candidate_bnn'];assert sha(c)==r['control_bnn_sha256']and sha(x)==r['candidate_bnn_sha256'];models[r['seed']]=(ex.read_btnn(c),ex.read_btnn(x))
rec=[]
for i in range(6):
 w=rdir/f'worker{i}';r=json.load((w/'RECEIPT.json').open());assert r in ref['worker_receipts']and sha(w/'RAW.tsv')==r['raw_sha256'];data=list(csv.DictReader((w/'RAW.tsv').open(),delimiter='\t'));subset=rows[i::6];assert len(data)==len(subset)
 for q,z in zip(subset,data):
  assert int(z['position'])==q['id'];y=int(z['score'])
  if int(z['actual_nodes'])!=200000 or int(z['depth'])<2 or abs(y)>=31872:continue
  vals={}
  for seed,(a,b)in models.items():
   ca=int(ex.ref_cp_fen(a,q['true_fen']));cb=int(ex.ref_cp_fen(b,q['true_fen']));vals[str(seed)]=dict(control=ca,candidate=cb)
  rec.append(dict(game=q['game_id'],deep=y,phase=q['phase'],pred=vals))
assert len(rec)==ref['n']
groups=collections.defaultdict(list)
for i,r in enumerate(rec):groups[r['game']].append(i)
idxs=list(groups.values());rng=np.random.default_rng(2026122558)
out={}
for seed in ('79','83'):
 y=np.array([r['deep']for r in rec]);a=np.array([r['pred'][seed]['control']for r in rec]);b=np.array([r['pred'][seed]['candidate']for r in rec]);delta=abs(b-y)-abs(a-y);draw=[]
 for _ in range(4000):
  sampled=rng.integers(0,len(idxs),len(idxs));inds=[i for j in sampled for i in idxs[j]];draw.append(float(np.mean(delta[inds])))
 out[seed]=dict(control_mae=float(np.mean(abs(a-y))),candidate_mae=float(np.mean(abs(b-y))),delta_mae=float(np.mean(delta)),cluster95=[float(x)for x in np.quantile(draw,[.025,.975])],actual_cp_difference_count=int((a!=b).sum()),mean_abs_control_candidate_cp=float(np.mean(abs(a-b))),max_abs_control_candidate_cp=int(abs(a-b).max()))
r=dict(scope='Existing E055 correlated reference on fresh E050 development validation; diagnostic only, no Elo/independent generalization claim, no new search/labels/training',n=len(rec),unique_games=len(groups),source_reference_report_sha256=sha(rdir/'REPORT.json'),results=out)
(P/'E058-DEV-REFERENCE.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
