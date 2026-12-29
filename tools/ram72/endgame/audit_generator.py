"""Counterfactual audit of historical/current bt_gen adjudication rules on actual own complete traces.
Not a reconstruction of actual historical training-set counts. Oracle is evaluation only.
"""
import argparse,collections,hashlib,json
from pathlib import Path
import chess
from diagnose import oracle_open,oracle
from verify_night_selfplay import sha,require

def evalgame(g,tb,kind):
 if kind=='targeted':
  b=chess.Board(g['start']);moves=g['moves'];true=g['result'];assert g['reason']=='terminal'
 else:
  b=chess.Board();
  for x in g['prefix']:b.push_uci(x)
  moves=g['search'];true=g['result']
 start_cp=moves[0].get('cp') if moves else None;passed=start_cp is not None and abs(start_cp)<=300
 dead=0;plus=0;minus=0;event=None; eligible=collections.Counter();unknown=False
 for ply,m in enumerate(moves):
  mv=b.parse_uci(m['uci']); cp=m.get('cp')
  if event is None and cp is not None and not unknown:
   white=cp if b.turn else -cp;a=abs(cp)
   if not b.is_check() and not b.is_capture(mv) and mv.promotion is None and a<4000 and b.halfmove_clock<80 and dead<4:
    eligible['all']+=1;eligible['high_score']+=a>1000;eligible['bare']+=len(b.piece_map())<9
   plus=plus+1 if white>=1000 else 0;minus=minus+1 if white<=-1000 else 0;dead=dead+1 if ply>=40 and a<10 and len(b.piece_map())<16 else 0
   if plus>=4 or minus>=4 or dead>=10:
    label='1-0' if plus>=4 else '0-1' if minus>=4 else '1/2-1/2';w,d=oracle(tb,b,True);event={'label':label,'ply':ply,'white_wdl':w,'white_dtz':d,'halfmove':b.halfmove_clock,'kind':'win' if plus>=4 or minus>=4 else 'draw','clock_proxy_win':w in (-2,2) and d is not None and abs(d)+b.halfmove_clock<=100}
  elif cp is None and event is None:unknown=True
  b.push(mv)
 o=b.outcome(claim_draw=False);require(o is not None and o.result()==true,'trace not actually terminal')
 return passed,event,unknown,eligible,true

def main():
 p=argparse.ArgumentParser();p.add_argument('--pilot',required=True);p.add_argument('--wave',required=True);p.add_argument('--oracle',required=True);p.add_argument('--out',required=True);a=p.parse_args();tb=oracle_open(Path(a.oracle));result={};sources=[]
 paths=[('targeted',Path(a.pilot)/f'n{n}/games.jsonl') for n in (10000,20000)]+[('general',Path(a.wave)/f'worker-{i}/games.jsonl') for i in range(6)]
 for kind,path in paths:
  source=[]
  for l in path.open():
   g=json.loads(l)
   if kind=='targeted' and g['reason']!='terminal':continue
   ident=g.get('gid',g.get('game_id')); rank=hashlib.sha256(str(ident).encode()).hexdigest();source.append((rank,g))
  if kind=='general':source=sorted(source,key=lambda x:x[0])[:80]
  sources.append({'kind':kind,'file':path.parent.name,'sha256':sha(path),'sample':len(source)})
  for _,g in source:
   k=f'{kind}:{g["budget"]}';z=result.setdefault(k,collections.Counter());z['games']+=1;passed,event,unknown,eligible,true=evalgame(g,tb,kind);z['start_reject']+=not passed;z['unknown_before_event']+=unknown;z.update({'quiet_candidates_before_event':eligible['all'],'quiet_high_score_before_event':eligible['high_score'],'quiet_bare_before_event':eligible['bare']})
   if event:
    z['adjudicated_'+event['kind']]+=1;z['adjudication_disagrees_terminal']+=event['label']!=true;z['early_draw_but_later_win']+=event['kind']=='draw' and true!='1/2-1/2';z['early_win_but_later_not_same_win']+=event['kind']=='win' and event['label']!=true;z['early_draw_clock_proxy_WDL2']+=event['kind']=='draw' and event['clock_proxy_win'];
    if passed:z['adjudicated_after_start_gate']+=1;z['after_gate_disagrees_terminal']+=event['label']!=true;z['after_gate_early_draw_but_later_win']+=event['kind']=='draw' and true!='1/2-1/2'
  if kind=='general':
   rr=json.loads((path.parent/'receipt.json').read_text());at=[json.loads(l) for l in (path.parent/'attempts.jsonl').open()];z=result.setdefault('general:'+str(rr['budget']),collections.Counter());z['full_worker_attempts']+=len(at);z['full_worker_length_unresolved']+=sum(x['reason']=='unresolved' for x in at);z['full_worker_deadline_excluded']+=sum(x['reason']=='deadline' for x in at)
 tb.close();report={'status':'COUNTERFACTUAL_DIAGNOSTIC_ONLY','source_rules':'gen_main.cpp current blob69d4b04af2aadd32ba4661f27cbf1e5717e70e3b and frozen source same gates','sources':sources,'metrics':{k:dict(v) for k,v in result.items()},'limits':'Own complete paths 10k/20k; applied historical thresholds without stopping path; not actual old corpus distribution. WDL2+DTZ clock proxy ignores repetition, not theorem with actual history. No training labels.'};Path(a.out).write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report['metrics'],indent=2))
if __name__=='__main__':main()
