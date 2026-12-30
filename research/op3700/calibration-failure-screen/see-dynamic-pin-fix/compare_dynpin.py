"""Actual value comparison on prior 904 and AG03 legal cases; ordinary path remains LVA."""
import json,subprocess,sys,collections
from pathlib import Path
import chess
D=Path(__file__).parent;P=D.parent/'see-promotion-fix'
VAL={1:100,2:310,3:330,4:500,5:950,6:20000}
def immediate(b,m):return (100 if b.is_en_passant(m) else VAL[b.piece_type_at(m.to_square)] if b.is_capture(m) else 0)+(VAL[m.promotion]-100 if m.promotion else 0)
def reply(b,target):
 best=0
 for m in list(b.generate_legal_captures(to_mask=chess.BB_SQUARES[target])):
  gain=immediate(b,m);b.push(m);score=gain-reply(b,target);b.pop();best=max(best,score)
 return best
def oracle(b,m):
 g=immediate(b,m);b.push(m);v=g-reply(b,m.to_square);b.pop();return v
ag=json.loads((D/'ag03-cases.json').read_text())
for mirrored in (False,True):
 b=chess.Board('4k3/8/4n3/8/3pR3/8/8/K3R3 w - - 0 1');move=chess.Move.from_uci('e4d4')
 if mirrored:b=b.mirror();move=chess.Move(chess.square_mirror(move.from_square),chess.square_mirror(move.to_square))
 assert b.is_valid() and move in b.legal_moves
 ag.append(dict(category='new_pin_threshold_crossing',mirror=mirrored,fen=b.fen(),move=move.uci(),reference=oracle(b,move)))
(D/'ag03-plus-cases.json').write_text(json.dumps(ag,indent=2,sort_keys=True)+'\n')
(D/'ag03-plus.tsv').write_text(''.join(f"{c['fen']}|{c['move']}|{c['reference']}|PROMO_RANDOM\n" for c in ag))
cases=json.loads((P/'cases.json').read_text())
# All old promotion fallback cases must remain exact; ordinary cases may now
# differ when simulated dynamic pin is corrected, distinguish against exact oracle.
def get(exe,cases):
 cmd=''.join(f"position fen {x['fen']}\nsee {x['move']}\n" for x in cases)+'quit\n'
 r=subprocess.run([exe],input=cmd,text=True,capture_output=True,timeout=60,check=True)
 vals=[int(s.split()[-1]) for s in r.stdout.splitlines() if s.startswith('info string see ')]
 assert len(vals)==len(cases),(len(vals),len(cases));return vals
if len(sys.argv)==3:
 old,new=sys.argv[1:];a=get(old,ag);b=get(new,ag);oa=get(old,cases);ob=get(new,cases)
 changes=[dict(index=i,fen=x['fen'],move=x['move'],legal_ref=x['expected'],old=v,new=w) for i,(x,v,w) in enumerate(zip(cases,oa,ob)) if not x['trigger'] and v!=w]
 report=dict(ag_cases=len(ag),ag_old_mismatch=sum(v!=x['reference'] for x,v in zip(ag,a)),ag_new_mismatch=sum(v!=x['reference'] for x,v in zip(ag,b)),ag_rows=[dict(category=x['category'],mirror=x['mirror'],move=x['move'],ref=x['reference'],old=v,new=w) for x,v,w in zip(ag,a,b)],promo_trigger_mismatch=sum(x['trigger'] and w!=x['expected'] for x,w in zip(cases,ob)),promo_trigger_changes=sum(x['trigger'] and v!=w for x,v,w in zip(cases,oa,ob)),nontrigger_changes=len(changes),nontrigger_improved=sum(x['old']!=x['legal_ref'] and x['new']==x['legal_ref'] for x in changes),nontrigger_worsened=sum(x['old']==x['legal_ref'] and x['new']!=x['legal_ref'] for x in changes),nontrigger_other_changes=changes)
 (D/'comparison.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print({k:v for k,v in report.items() if k not in ('ag_rows','nontrigger_other_changes')})
 for r in report['ag_rows']:
  if r['old']!=r['new'] or r['ref']!=r['new']:print(r)
 assert report['ag_new_mismatch']==0 and report['promo_trigger_mismatch']==0 and report['promo_trigger_changes']==0 and report['nontrigger_worsened']==0
