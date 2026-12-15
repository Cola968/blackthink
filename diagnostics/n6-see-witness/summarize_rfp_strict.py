"""Reuse only official adjudications for identical FEN/move pairs; no SF11 counts."""
import csv,json,pathlib
p=pathlib.Path(__file__).parent
base=p.parent/"n6-eval-role"
def jl(f):return [json.loads(l) for l in f.read_text().splitlines() if l]
suite={x['idx']:x for x in jl(base/'suite.jsonl')}
cache={}
def put(i,m,g):
 if (i,m) in cache:assert cache[i,m]==g,(i,m)
 cache[i,m]=g
for i,x in suite.items():
 for k in ('base','known'):put(i,x[k]['move'],x[k]['gross'])
for x in jl(base/'official-new-source.jsonl'):
 i=x['index']; assert x['fen']==suite[i]['fen'] and x['reference_cp']==suite[i]['ref']
 put(i,x['old_move'],x['old_gross']);put(i,x['new_move'],x['new_gross'])
output={}; pending={}
for h,k in [(256,'known'),(512,'base')]:
 rows=list(csv.DictReader((p/f'rfp-strict-504-h{h}.tsv').open(),delimiter='\t'))
 assert len(rows)==len(suite)==504 and len({x['idx'] for x in rows})==504
 hit=saved=new=changed=0; unknown=[]; old_unknown=[]; rescue=[]; regression=[]
 for row in rows:
  i=int(row['idx']);s=suite[i]; m=row['best'];old=s[k];changed+=m!=old['move']
  g=False if s['ref']<-150 else cache.get((i,m))
  if g is None:
   unknown.append(i)
   if old['gross']:old_unknown.append(i)
   pending.setdefault((i,m),{'idx':i,'fen':s['fen'],'reference_cp':s['ref'],'move':m,'arms':[]})['arms'].append(f'rfp_strict_h{h}')
  elif g:
   hit+=1
   if not old['gross']:regression.append(i)
  elif old['gross']:rescue.append(i)
 output[f'H{h}']={'positions':len(rows),'baseline_gross':sum(s[k]['gross'] for s in suite.values()),'changed_moves':changed,'known_gross':hit,'unknown':len(unknown),'gross_upper':hit+len(unknown),'confirmed_saved':rescue,'confirmed_new':regression,'unknown_previously_gross':old_unknown}
(p/'rfp-strict-504-summary.json').write_text(json.dumps(output,indent=2)+'\n')
(p/'rfp-strict-504-pending.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in pending.values()))
print(json.dumps(output,indent=2));print('unique judge pairs:',len(pending))
