"""Resumable read-only full original accepted game/BTD draw-claim audit.
One scope atomic receipt, original no-claim data never changed, no external labels.
"""
import argparse,collections,hashlib,json,pathlib,time,os
import chess
from verify_night_selfplay import sha,REC,packed,phase
from claim_core import new_state,advance,automatic_from_history,claim_flags,crosscheck
here=pathlib.Path(__file__).parent.resolve()
runs=here.parent.parent.parent/'night/handover-g3/runs'
out=here/'receipts';out.mkdir(exist_ok=True)
gate='8f925895d47405254d1747b5b78974139d571a4e4f41e17ecb472f90d6efa273'
def frozen():
 scopes=[('scout',runs/'scout-verified',runs)]+[(s.name,s/'verified',s) for s in sorted(runs.glob('wave-*')) if int(s.name.split('-')[-1])<=151 and (s/'verified/verified.json').exists()]
 assert len(scopes)==49
 rows=[];pop=collections.Counter();records=0
 for name,v,w in scopes:
  rec=json.loads((v/'verified.json').read_text());assert rec['status']=='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY'
  for a in rec['workers']:pop[a['budget']]+=a['terminal_games']
  records+=sum(x['rows'] for x in rec['files'].values())
  rows.append({'scope':name,'verified_path':str(v.relative_to(runs)),'worker_root':str(w.relative_to(runs)),'verified_sha':sha(v/'verified.json'),'terminal_games':sum(a['terminal_games'] for a in rec['workers']),'admitted_records':sum(x['rows'] for x in rec['files'].values())})
 assert pop=={10000:43228,20000:24112} and records==2744065
 m={'scope':'ORIGINAL_20261229_NIGHT_ONLY_READ_ONLY_AUDIT','population':dict(pop),'admitted_records':records,'sources':rows,'audit_code_sha':sha(__file__),'claim_core_sha':sha(here/'claim_core.py'),'fixture_sha':sha(here/'test_claim_core.py')}
 return m
def manifest():
 m=frozen();p=here/'full-manifest.json'
 if p.exists():assert json.loads(p.read_text())==m,'pinned manifest changed'
 else:p.write_text(json.dumps(m,indent=2,sort_keys=True)+'\n')
 return m
def one_scope(s,deadline):
 v=runs/s['verified_path'];w=runs/s['worker_root'];p=v/'verified.json';assert sha(p)==s['verified_sha'];rec=json.loads(p.read_text());admitted=collections.defaultdict(collections.Counter)
 for n,f in rec['files'].items():
  fp=v/n;assert sha(fp)==f['sha256']
  raw=fp.read_bytes();assert len(raw)==f['rows']*REC.size
  for i,t in enumerate(REC.iter_unpack(raw)):
   admitted[t[-1]][raw[i*REC.size:(i+1)*REC.size]]+=1
 stats=collections.defaultdict(collections.Counter);affected=[];scope_ids=set();source_receipts=[]
 for a in rec['workers']:
  wr=w/a['path'];rp=wr/'receipt.json';assert sha(rp)==a['receipt_sha256'];rr=json.loads(rp.read_text());assert rr['gate_sha256']==gate and rr['budget']==a['budget'] and rr['terminal_games']==a['terminal_games']
  lp=wr/'games.jsonl';assert sha(lp)==rr['ledger_sha256']
  ap=wr/'attempts.jsonl';attempts=[json.loads(l) for l in ap.open()];assert len(attempts)==rr['attempts'] and len({x['gid'] for x in attempts})==len(attempts)
  terminals={x['gid']:x for x in attempts if x['reason']=='terminal'};assert len(terminals)==rr['terminal_games']
  assert sum(x['nodes'] for x in attempts)==rr['native_nodes']
  source_receipts.append({'path':str(wr.relative_to(runs)),'receipt_sha':a['receipt_sha256'],'ledger_sha':rr['ledger_sha256'],'attempts_sha':sha(ap)})
  count=0;z=stats[a['budget']];worker_candidates=0
  for line in lp.open():
   if time.monotonic()>deadline:raise TimeoutError(s['scope'])
   g=json.loads(line);gid=g['game_id'];seed=g['seed'];budget=g['budget'];assert budget==a['budget'] and gid in terminals and gid not in scope_ids and terminals[gid]['seed']==seed
   scope_ids.add(gid);count+=1;selected=[];first_any=None;first_loser=None;first_winner=None;first_rule={};claim_events=0
   result=g['result'];assert result in ('1-0','0-1','1/2-1/2');winner=None if result=='1/2-1/2' else (result=='1-0')
   b,rep,dup=new_state();moves=g['prefix']+g['search'];assert 8<=len(g['prefix'])<=20 and 0<len(g['search'])<=400;actual_nodes=0
   for ply,x in enumerate(moves):
    prefix=ply<len(g['prefix']);m=b.parse_uci(x if prefix else x['uci']);assert m in b.legal_moves
    assert automatic_from_history(b,rep,True) is None
    if ((gid+ply)%8192)==0:assert b.outcome(claim_draw=False) is None
    flags=claim_flags(b,rep,dup,True)
    # Every first positive event per game/rule and a reproducible subset of
    # later/negative events cross-check against independent python-chess APIs.
    if flags:
     claim_events+=1;ev={'ply':ply,'side':'W' if b.turn else 'B','halfmove':b.halfmove_clock,'prefix':prefix,'witnesses':flags}
     if any(k not in first_rule for k in flags) or ((gid+ply)%257)==0:crosscheck(b,flags);z['claim_positive_crosschecks']+=1
     if first_any is None:first_any=ev
     if winner is not None:
      if b.turn!=winner and first_loser is None:first_loser=ev
      if b.turn==winner and first_winner is None:first_winner=ev
     for k in flags:
      if k not in first_rule:first_rule[k]=ev
    elif ((gid+ply)%2048)==0:crosscheck(b,flags);z['claim_negative_crosschecks']+=1
    if not prefix:
     assert type(x['nodes']) is int and 0<x['nodes']<=budget+max(64,budget//100)
     actual_nodes+=x['nodes']
     if x['sel']:
      cp=x['cp'];assert type(cp) is int and abs(cp)<4000 and x['nodes']>=budget and x['aligned'] is True and x['completed_depth']>0
      assert not b.is_check() and not b.is_capture(m) and m.promotion is None and b.halfmove_clock<80
      ph=phase(b);assert ph in ('end','mid')
      k=packed(b);wdl=1 if winner is None else 2 if winner==b.turn else 0
      raw=REC.pack(int.from_bytes(k[:8],'little'),k[8:24],cp,wdl,k[24],gid)
      hit=admitted[gid][raw]>0
      if hit:admitted[gid][raw]-=1
      selected.append((ply,hit,wdl,ph));worker_candidates+=1
    rep,dup=advance(b,m,rep,dup)
   o=b.outcome(claim_draw=False);assert o is not None and o.result()==result
   assert actual_nodes==terminals[gid]['nodes']
   assert automatic_from_history(b,rep)==o.termination.name
   assert not any(admitted[gid].values()),'BTD retained record lacks exact full ledger occurrence'
   z['games']+=1;z['plies']+=len(moves);z['selected_candidates']+=len(selected);z['admitted']+=sum(x[1] for x in selected);z['result_'+result]+=1;z['automatic_'+o.termination.name]+=1
   z['claimable_games']+=first_any is not None;z['claim_events']+=claim_events
   for k in first_rule:z['games_'+k]+=1
   row={'gid':gid,'budget':budget,'actual_result':result,'automatic_reason':o.termination.name,'first_any':first_any,'first_loser':first_loser,'first_winner':first_winner,'first_rule':first_rule,'claim_events':claim_events,'selected':len(selected),'admitted':sum(x[1] for x in selected)}
   for label,ev in [('first_any',first_any),('first_loser',first_loser),('first_winner',first_winner)]:
    if ev is None or winner is None:continue
    z[label+'_decisive_games']+=1;z[label+'_claimant_eventual_loser']+=(ev['side']==('B' if winner else 'W'));z[label+'_prefix_games']+=ev['prefix']
    for rule in ev['witnesses']:z[label+'_rule_'+rule]+=1
    for ply,hit,wdl,ph in selected:
     stage='before' if ply<ev['ply'] else 'at_or_after';z[label+'_selected_'+stage]+=1;z[label+'_admitted_'+stage]+=hit
     if hit:z[label+'_admitted_'+stage+'_'+('win' if wdl==2 else 'loss')]+=1
    row[label+'_admitted_before']=sum(hit and ply<ev['ply'] for ply,hit,wdl,ph in selected)
    row[label+'_admitted_at_or_after']=sum(hit and ply>=ev['ply'] for ply,hit,wdl,ph in selected)
   if first_any:affected.append(row)
  assert count==rr['terminal_games'] and worker_candidates==rr['candidates']
 assert not any(any(c.values()) for c in admitted.values())
 assert len(scope_ids)==s['terminal_games'] and sum(x['admitted'] for x in stats.values())==s['admitted_records']
 data=''.join(json.dumps(a,separators=(',',':'),sort_keys=True)+'\n' for a in affected)
 q=out/(s['scope']+'-claims.jsonl');tmp=q.with_suffix('.tmp');tmp.write_text(data);os.replace(tmp,q)
 ids=out/(s['scope']+'-gameids.txt');tmp=ids.with_suffix('.tmp');tmp.write_text(''.join(f'{i}\n' for i in sorted(scope_ids)));os.replace(tmp,ids)
 report={'status':'COMPLETE_SCOPE','scope':s['scope'],'verified_sha':s['verified_sha'],'audit_code_sha':sha(__file__),'claim_core_sha':sha(here/'claim_core.py'),'worker_sources':source_receipts,'games':len(scope_ids),'actual_game_ids_sha':sha(ids),'admitted_records':s['admitted_records'],'claim_games':len(affected),'claims_sha':sha(q),'by_budget':{str(k):dict(v) for k,v in stats.items()}}
 rp=out/(s['scope']+'-receipt.json');tmp=rp.with_suffix('.tmp');tmp.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');os.replace(tmp,rp)
 return report
def checked(s):
 rp=out/(s['scope']+'-receipt.json')
 if not rp.exists():return None
 p=json.loads(rp.read_text());assert p['status']=='COMPLETE_SCOPE' and p['verified_sha']==s['verified_sha'] and p['games']==s['terminal_games'] and p['admitted_records']==s['admitted_records'] and p['audit_code_sha']==sha(__file__) and p['claim_core_sha']==sha(here/'claim_core.py')
 assert sha(out/(s['scope']+'-claims.jsonl'))==p['claims_sha'] and sha(out/(s['scope']+'-gameids.txt'))==p['actual_game_ids_sha']
 return p
def aggregate(m):
 stats=collections.defaultdict(collections.Counter);done=[];affected=[];ids=set();hold=[]
 for s in m['sources']:
  a=checked(s)
  if a is None:continue
  done.append(s['scope'])
  for b,z in a['by_budget'].items():stats[b].update(z)
  for line in (out/(s['scope']+'-gameids.txt')).open():
   gid=int(line);assert gid not in ids;ids.add(gid)
  for line in (out/(s['scope']+'-claims.jsonl')).open():
   x=json.loads(line)
   if x['first_loser'] is not None:hold.append({'gid':x['gid'],'budget':x['budget'],'admitted':x['admitted'],'first_loser':x['first_loser']})
   affected.append(x)
 hp=here/'derived-hold-gameids.jsonl';hp.write_text(''.join(json.dumps(x,separators=(',',':'),sort_keys=True)+'\n' for x in sorted(hold,key=lambda x:x['gid'])))
 report={'status':'COMPLETE' if len(done)==49 else 'PARTIAL','manifest_sha':sha(here/'full-manifest.json'),'scopes_done':done,'scope_count':len(done),'games':len(ids),'admitted':sum(s['admitted'] for s in stats.values()),'claim_games':len(affected),'decisive_eventual_loser_claim_games':len(hold),'hold_gameids_sha':sha(hp),'by_budget':{k:dict(v) for k,v in stats.items()},'policy':'READ_ONLY. Actual no-claim outcome preserved, first eventual loser legal-claim decisive game proposed whole-game hold only. No relabeling, no data release, no training. Original accepted BTD counts, before later known exclusions.'}
 p=here/'aggregate.json';p.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');return report
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--seconds',type=int,default=240);p.add_argument('--max-scopes',type=int,default=12);a=p.parse_args();assert 0<a.seconds<=270
 start=time.monotonic();deadline=start+a.seconds;m=manifest();print('PINNED',sha(here/'full-manifest.json'),len(m['sources']),flush=True)
 n=0
 for s in m['sources']:
  if checked(s):continue
  if time.monotonic()>=deadline or n>=a.max_scopes:break
  try:r=one_scope(s,deadline)
  except TimeoutError:print('TIMEOUT_SCOPE_NO_RECEIPT',s['scope'],flush=True);break
  n+=1;print('VERIFIED',r['scope'],r['games'],r['admitted_records'],r['claim_games'],flush=True)
 report=aggregate(m);print(json.dumps(report,indent=2),flush=True)
