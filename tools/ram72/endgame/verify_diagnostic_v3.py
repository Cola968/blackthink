"""Independent legal/outcome/manifest/clock/node replay for diagnostic matrices."""
import argparse,collections,hashlib,json,math,random,statistics
from pathlib import Path
import chess
from diagnose import BUDGETS,TOGGLES,oracle_open,oracle
from verify_night_selfplay import sha,require

def boot(diff):
 if not diff:return None
 r=random.Random(3700); vals=sorted(sum(r.choices(diff,k=len(diff)))/len(diff) for _ in range(4000));return [vals[100],vals[3899]]
def verify(mf,folder,tb):
 m=json.loads(mf.read_text());r=json.loads((folder/'receipt.json').read_text());ledger=folder/'games.jsonl';require(r['manifest_sha']==sha(mf) and r['ledger_sha']==sha(ledger),'diagnostic receipt mismatch');start={g['id']:g for g in m['starts']};mode=r['mode']; expected=({(g['id'],b,'BASE') for g in m['starts'] for b in BUDGETS} if mode=='depth' else {(g['id'],b,'BASE') for g in m['starts'] if g['name'] in ('KBN-K','KBB-K') for b in (10000,20000)} if mode=='confirm_base' else {(g['id'],b,'DiagKbnGuide' if g['name']=='KBN-K' else 'DiagKbbGuide') for g in m['starts'] if g['name'] in ('KBN-K','KBB-K') for b in (10000,20000)} if mode=='guide' else {(g['id'],20000,v) for g in m['starts'] for v in TOGGLES}); seen={};counts=collections.defaultdict(collections.Counter);n=0;align=0;reference_missing=0
 for line in ledger.open():
  g=json.loads(line);key=(g['start_id'],g['budget'],g['variant']);require(key in expected and key not in seen,'illegal start/budget/variant pairing');s=start[key[0]];require(g['start']==s['fen'] and g['attacker']==s['attacker'] and g['start_wdl']==s['wdl_reference'],'manifest mismatch');b=chess.Board(s['fen']);at=s['attacker'];nn=0;secs=0;loss=None;prev=None; att_claims=0
  for i,q in enumerate(g['moves']):
   require(b.outcome(claim_draw=False) is None,'move after game over');require(not (b.turn!=at and b.can_claim_draw()),'move after defender draw claim'); att_claims+=b.turn==at and b.can_claim_draw();require(q['attacker_turn']==(b.turn==at) and q['clock']==b.halfmove_clock,'position context mismatch');mv=b.parse_uci(q['uci']);lim=g['budget'] if b.turn==at else 20000;require(type(q['nodes']) is int and 0<q['nodes']<=lim+max(64,lim//100) and q['search_s']>=0 and type(q['aligned']) is bool,'bad nodes/time telemetry');nn+=q['nodes'];secs+=q['search_s'];align+=q['aligned']; n+=1
   # Reprobe independently; the oracle never supplies any label to the engine.
   w,d=oracle(tb,b,at);require(w==q['wdl_attacker'] and d==q['dtz_attacker'],'oracle replay mismatch');reference_missing+=w is None
   if s['wdl_reference']==2 and w is not None and w<2 and loss is None:loss={'ply':i,'wdl':w,'previous':prev}
   prev=w;b.push(mv)
  o=b.outcome(claim_draw=False);w,d=oracle(tb,b,at);require((w,d)==(g['final_wdl'],g['final_dtz']),'final oracle mismatch')
  if s['wdl_reference']==2 and w is not None and w<2 and loss is None and not o:loss={'ply':len(g['moves']),'wdl':w,'previous':prev}
  require(loss==g['lost_theoretical_win'] and att_claims==g['claimable_attacker'],'claim/reference transition mismatch');require(nn==g['nodes'] and abs(secs-g['search_seconds'])<1e-6,'node/timing mismatch')
  if o:require(g['result']==o.result() and g['termination']==o.termination.name,'natural outcome mismatch')
  elif g['termination']=='DEFENDER_LEGAL_DRAW_CLAIM':require(b.turn!=at and b.can_claim_draw() and g['result']=='1/2-1/2','invalid defender draw claim')
  else:require(g['termination'] in ('deadline','ply-cap') and g['result'] is None,'false result for incomplete game')
  won=g['result']==('1-0' if at else '0-1');require(won==g['attacker_win'],'winner mismatch');seen[key]=g; z=counts[(g['variant'],g['budget'],str(s['wdl_reference']))];z['games']+=1;z['wins']+=won;z['draws']+=g['result']=='1/2-1/2';z['losses']+=g['result'] in ('1-0','0-1') and not won;z['unresolved']+=g['result'] is None;z['nodes']+=nn;z['search_ms']+=round(secs*1000);z['ref_loss']+=loss is not None
 require(len(seen)==r['games'] and len(expected)==r['expected'],'matrix count mismatch');return seen,{'mode':mode,'receipt_sha':sha(folder/'receipt.json'),'games':len(seen),'expected':len(expected),'legal_plies':n,'aligned_plies':align,'unknown_oracle_plies':reference_missing,'counts':{f'{k[0]}:{k[1]}:{k[2]}':dict(z) for k,z in counts.items()}}

def paired(base,other,manifest,b,variant):
 d=[];class_stats=collections.defaultdict(collections.Counter); nps=collections.Counter();forbidden=0
 for s in manifest['starts']:
  x=base.get((s['id'],20000,'BASE'));y=other.get((s['id'],b,variant));
  if not x or not y:continue
  cl=class_stats[s['name']];cl['pairs']+=1;cl['baseline_win']+=x['attacker_win'];cl['candidate_win']+=y['attacker_win'];cl['baseline_unresolved']+=x['result'] is None;cl['candidate_unresolved']+=y['result'] is None
  if s['wdl_reference']==2:
   # Unresolved is a non-conversion, never a draw. Paired difference over all starts.
   d.append(int(y['attacker_win'])-int(x['attacker_win']));nps['base_nodes']+=x['nodes'];nps['candidate_nodes']+=y['nodes'];nps['base_ms']+=round(x['search_seconds']*1000);nps['candidate_ms']+=round(y['search_seconds']*1000)
 return {'known_win_pairs':len(d),'conversion_delta_pp':100*sum(d)/len(d) if d else None,'paired_bootstrap95_pp':[100*q for q in boot(d)] if d else None,'classes':{k:dict(v) for k,v in class_stats.items()},'nps_base':nps['base_nodes']/(nps['base_ms']/1000) if nps['base_ms'] else None,'nps_candidate':nps['candidate_nodes']/(nps['candidate_ms']/1000) if nps['candidate_ms'] else None,'note':'Exploratory paired conversion only; not Elo. Unresolved not converted, counted separately.'}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--manifest',required=True);p.add_argument('--oracle',required=True);p.add_argument('--depth',required=True);p.add_argument('--ablate');p.add_argument('--out',required=True);a=p.parse_args();mf=Path(a.manifest);trytb=oracle_open(Path(a.oracle));base,summary=verify(mf,Path(a.depth),trytb);m=json.loads(mf.read_text());report={'status':'DIAGNOSTIC_EVAL_ONLY','depth':summary,'paired_depth':{str(b):paired(base,base,m,b,'BASE') for b in BUDGETS if b!=20000}}
 if a.ablate:
  alt,s2=verify(mf,Path(a.ablate),trytb);report['ablate']=s2;report['paired_ablations']={v:paired(base,alt,m,20000,v) for v in TOGGLES}
 trytb.close();Path(a.out).write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps({'depth_games':summary['games'],'legal_plies':summary['legal_plies'],'paired_depth':{k:(v['known_win_pairs'],v['conversion_delta_pp'],v['paired_bootstrap95_pp']) for k,v in report['paired_depth'].items()},'paired_ablations':{k:(v['known_win_pairs'],v['conversion_delta_pp'],v['paired_bootstrap95_pp']) for k,v in report.get('paired_ablations',{}).items()}},indent=2))
