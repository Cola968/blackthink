import pathlib,hashlib,json,collections
P=pathlib.Path(__file__).resolve().parent
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
archive=json.loads((P/'archive-receipts.json').read_text())
allrows=set();summ=collections.defaultdict(collections.Counter);shards=[];candidates={'corrected':[],'corrected_scout':[],'old_biased':[]}
for d in sorted(P.glob('shard-*')):
 if not (d/'REPORT.json').exists():continue
 rep=json.loads((d/'REPORT.json').read_text());m='corrected_scout' if rep.get('production_method','').startswith('equal-game scout-constrained') else 'corrected' if rep.get('production_method','').startswith('equal-game') else 'old_biased'
 rows=[json.loads(l) for l in (d/'retained.jsonl').open()]; assert len(rows)==rep['eligible_local_candidates'];assert sha(d/'retained.jsonl')==rep['files']['retained.jsonl']
 keys=[r['network_symmetry_sha256'] for r in rows];assert len(keys)==len(set(keys));assert not (allrows & set(keys));allrows.update(keys);candidates[m].extend(keys)
 counts=collections.Counter(); counts.update(rep['split_counts']);counts.update(rep['side']);counts.update(rep['phase']);counts.update(rep['counts']);counts['retained'] = len(rows);counts['games_attempted']=rep['games_attempted'];counts['valid_complete_games']=rep['valid_complete_games'];counts['all_actual_nodes']=rep['all_actual_nodes']
 if m.startswith('corrected'):
  g=[json.loads(l) for f in d.glob('worker*.jsonl') for l in f.open()];counts['all_teacher_actual_nodes']=sum(x['stats']['nodes_sampled'] for x in g);counts['all_game_actual_nodes']=sum(x['stats']['nodes_fast'] for x in g);counts['all_scout_actual_nodes']=sum(x['stats'].get('nodes_scout',0) for x in g);assert counts['all_actual_nodes']==counts['all_teacher_actual_nodes']+counts['all_game_actual_nodes']+counts['all_scout_actual_nodes']
 summ[m].update(counts)
 file='GEN17-Independent-'+d.name+'.zip';r=archive.get(file,{}); assert not r or sha(P/file)==r['sha256']
 shards.append({'name':d.name,'method':m,'seed_range':rep['seeds'],'rep_sha256':sha(d/'REPORT.json'),'retained_sha256':sha(d/'retained.jsonl'),'counts':dict(counts),'selfplay_seconds':rep['selfplay_wall_seconds'],'end_to_end_seconds':rep['end_to_end_wall_seconds'],'actual_effective_cores':rep['observed_effective_cpu_cores'],'archive_name':file,'archive_receipt':r,'archive_bytes':(P/file).stat().st_size if (P/file).exists() else None})
hashes={k:hashlib.sha256(''.join(sorted(v)).encode()).hexdigest() for k,v in candidates.items()}
result={'status':'PARTIAL_FILTERED_QUARANTINE_ONLY','training_authorized':False,'corrected_only_gen17':True,'holdout_coverage':{'known_TierAB':2469111,'prior_dot':14126,'earlier_GEN17_pilot':1148,'technical_95':95,'parity_path_sha256':sha(P/'equalgame-parity-paths.json'),'newer_external_match_and_local8':'PENDING'},'all_unique_rowkeys':len(allrows),'subset_key_union_sha256':hashes,'summary':{k:dict(v) for k,v in summ.items()},'shards':shards,'parity_receipt_sha256':sha(P/'equalgame-parity-receipt.json'),'parity_archive':archive['GEN17-Equalgame-Teacher-Parity-24.zip']}
(P/'GEN17-NIGHT-CUMULATIVE-V2.json').write_text(json.dumps(result,indent=2));print(json.dumps(result['summary']))
