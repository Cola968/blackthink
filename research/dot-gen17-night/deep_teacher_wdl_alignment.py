"""Descriptive fixed-scale WDL alignment; not chess truth, no NNUE training or model selection."""
import pathlib,json,hashlib,numpy as np,collections
P=pathlib.Path(__file__).resolve().parent/'GEN17-DEEP-TEACHER-10K-QUARANTINE'
h=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
r=json.loads((P/'REPORT.json').read_text());assert h(P/'MATCHED-QUARANTINE.jsonl')==r['files']['MATCHED-QUARANTINE.jsonl']
rows=[json.loads(l) for l in (P/'MATCHED-QUARANTINE.jsonl').open()];assert len(rows)==len({x['game_id'] for x in rows})==r['matched_rows']
rng=np.random.default_rng(2026122502)
sig=lambda x:1/(1+np.exp(-x/400.0))
metrics={}
for split in ('train_candidate','devval'):
 for phase in ('all','opening','middlegame','endgame'):
  a=[x for x in rows if x['split']==split and (phase=='all' or x['phase']==phase)]
  y=np.array([x['outcome_stm'] for x in a]);c=np.array([x['teacher_40k']['cp'] for x in a]);b=np.array([x['teacher_160k']['cp'] for x in a]);e=(sig(c)-y)**2;f=(sig(b)-y)**2;d=f-e
  sums=[]
  for _ in range(50):
   i=rng.integers(0,len(a),size=(100,len(a)));sums.extend(d[i].mean(axis=1).tolist())
  metrics[f'{split}/{phase}']={'games':len(a),'brier40k':float(e.mean()),'brier160k':float(f.mean()),'delta':float(d.mean()),'paired95':np.quantile(sums,[.025,.975]).tolist(),'wdl':dict(collections.Counter(str(x) for x in y)),'sign_conflict40k':int(np.sum(c*(y-.5)<0)),'sign_conflict160k':int(np.sum(b*(y-.5)<0))}
out={'status':'TECHNICAL_WDL_ALIGNMENT_NOT_ELO_OR_TRAINING','source_sha256':h(P/'REPORT.json'),'scale_cp':400,'target':'realized weak own-Gen13 2500-node game result; not oracle or true WDL likelihood','one_position_per_game':True,'metrics':metrics,'note':'No parameters fit; teacher scores transformed using pinned trainer SCALE=400. No NNUE model trained. Phase subsets exploratory.'}
f=P/'WDL-ALIGNMENT.json';f.write_text(json.dumps(out,indent=2));print(h(f),json.dumps(metrics))
