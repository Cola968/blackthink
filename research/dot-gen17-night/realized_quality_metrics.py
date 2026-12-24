#!/usr/bin/env python3
"""Aggregate quality of a pinned independently audited realized-only corpus (not Elo)."""
import collections,json,hashlib,pathlib,statistics,sys
P=pathlib.Path(__file__).resolve().parent
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
a=P/'REALIZED-V4-INDEPENDENT-AUDIT-V3-20261224.json';assert sha(a)=='6aafc4b6caa29fc7e0b3c55995e8a26f78c8f122986d929841aff01e4c09de42'
audit=json.loads(a.read_text());assert not audit['training_authorized']
opening_names=['Ruy Lopez','Italian','Sicilian','Caro-Kann','French','Queen gambit declined','King Indian','Nimzo Indian','English reversed Sicilian','Reti','Slav','Symmetrical English']
fam=[collections.Counter() for _ in opening_names];phase=collections.defaultdict(collections.Counter);whole=collections.Counter();budgets=collections.Counter();by_game=collections.Counter();scores=[];elapsed=0
for name,meta in audit['shards'].items():
 d=P/name;r=json.loads((d/'REPORT.json').read_text());assert sha(d/'REPORT.json')==meta['report_sha256'] and sha(d/'retained.jsonl')==meta['rows_sha256']
 elapsed+=r['end_to_end_wall_seconds'];budgets['teacher']+=r['all_teacher_actual_nodes'];budgets['game']+=r['all_game_actual_nodes'];budgets['scout']+=r['all_scout_actual_nodes']
 for f in d.glob('worker*.jsonl'):
  for l in f.open():
   g=json.loads(l);q=fam[g['index']%12];q['proposals']+=1
   if g['over']=='opening_rejected':q['rejected']+=1
   elif g['over']=='ply-limit':q['accepted']+=1;q['censored']+=1
   else:q['accepted']+=1;q['terminal']+=1;q['termination_'+g['over']]+=1
 for l in (d/'retained.jsonl').open():
  x=json.loads(l);i=int(x['game_id'].rsplit('-',1)[1]);q=fam[i%12];q['rows']+=1
  by_game[i]+=1;cp=x['teacher_cp_stm'];abs_cp=abs(cp);scores.append(abs_cp);wdl=x['outcome_stm'];p=phase[x['phase']]
  for c in (whole,p):
   c['rows']+=1;c['stm_'+x['stm']]+=1;c['split_'+x['split']]+=1;c['wdl_'+str(wdl)]+=1
   c['cp_abs_lt_100']+=abs_cp<100;c['cp_abs_lt_300']+=abs_cp<300;c['cp_abs_ge_500']+=abs_cp>=500
   c['pieces_le_4']+=x['pieces']<=4
   if abs_cp>=300:
    c['decisive_cp_proxy']+=1
    c['cp_gamesig_agree']+=(cp>0 and wdl==1.) or (cp<0 and wdl==0.)
    c['cp_gamesig_opposite']+=(cp>0 and wdl==0.) or (cp<0 and wdl==1.)
    c['cp_gamesig_draw']+=wdl==.5
assert whole['rows']==audit['totals']['retained']==108395 and sum(q['proposals'] for q in fam)==14880
whole['distinct_games_with_rows']=len(by_game)
families=[]
for n,q in zip(opening_names,fam):
 families.append({'family':n,**dict(q),'acceptance_fraction':q['accepted']/q['proposals'],'rows_fraction':q['rows']/whole['rows']})
out=P/'REALIZED-QUALITY-METRICS-V3-20261224.json';assert not out.exists()
r={'status':'TECHNICAL_AGGREGATE_ONLY_NO_TRAINING_AUTHORIZATION','training_authorized':False,'audit_sha256':sha(a),'quality':dict(whole),'phases':{k:dict(v) for k,v in phase.items()},'opening_families':families,'distribution_warning':'Equal proposal counts do not guarantee equal accepted opening-family distribution; acceptance scout is own Gen13, not external objective evaluation. Realized games are weak selfplay outcomes, sign bins not truth. No training gate or Elo inferred.','per_game_rows':{'median':statistics.median(by_game.values()),'maximum':max(by_game.values()),'mean':statistics.mean(by_game.values())},'absolute_cp_median':statistics.median(scores),'actual_nodes':dict(budgets),'total_measured_shard_end_to_end_seconds':elapsed,'retained_per_measured_shard_second':whole['rows']/elapsed}
out.write_text(json.dumps(r,indent=2,sort_keys=True)+'\n');print(sha(out));print(json.dumps(r,indent=2))
