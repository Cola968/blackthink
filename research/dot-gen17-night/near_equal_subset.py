import json,pathlib,collections,hashlib
P=pathlib.Path(__file__).resolve().parent
summary=collections.Counter();gamecounts=collections.Counter();keys=[];members=[]
for d in sorted(P.glob('shard-24451*')):
 if not (d/'REPORT.json').exists():continue
 rep=json.loads((d/'REPORT.json').read_text())
 if not rep.get('production_method','').startswith('equal-game'):continue
 results={x['seed']:x['result'] for l in (d/'games-complete.jsonl').open() if (x:=json.loads(l))}
 keep=set()
 for f in d.glob('worker*.jsonl'):
  for l in f.open():
   x=json.loads(l)
   if x['index'] not in results or not x['samples']:continue
   v=x['samples'][0]['cp']; s=x['samples'][0]
   if v is not None and abs(v)<=100 and s['actual_nodes']==int(rep['config'][rep['config'].index('--nodes')+1]) and s['depth']>=2:
    keep.add(x['index']);gamecounts[results[x['index']]]+=1
 for l in (d/'retained.jsonl').open():
  x=json.loads(l);seed=int(x['game_id'].rsplit('-',1)[1])
  if seed not in keep:continue
  keys.append(x['network_symmetry_sha256']);summary['positions']+=1;summary[x['split']]+=1;summary[x['stm']]+=1;summary[x['phase']]+=1
 members.extend(sorted(keep))
result={'status':'PARTIAL_FILTERED_QUARANTINE_ONLY','training_authorized':False,'rule':'first own independent sample exact requested nodes, depth >=2, abs(cp)<=100; true terminal game result; frozen on training/source diagnostics, no holdout tuning','games':dict(gamecounts),'positions':dict(summary),'key_union_sha256':hashlib.sha256(''.join(sorted(keys)).encode()).hexdigest(),'game_seeds':members}
(P/'GEN17-NEAR-EQUAL-SUBSET.json').write_text(json.dumps(result,indent=2));print(json.dumps({k:v for k,v in result.items() if k!='game_seeds'}))
