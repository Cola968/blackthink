"""Diagnostic-only first rook-pawn reference drop: cold re-search and raw NNUE ranking."""
import pathlib,json,collections,re,subprocess
import chess,chess.engine,chess.syzygy
from diagnose import oracle,configure
from targeted import gate_read
from verify_night_selfplay import orbit,sha
from produce_night_selfplay import telemetry
here=pathlib.Path(__file__).parent.resolve();r=here.parent.parent/'night';root=r/'handover-g3';exe,net,_=gate_read(root/'quarantine-gate.json')
frozen=json.loads((here/'practical-manifest.json').read_text());starts={s['id']:s for s in frozen['starts']}
critical=[]
for i in [0,1]:
 for l in (here/f'practical-lane{i}.jsonl').open():
  g=json.loads(l)
  if g['name']!='KRP-KR' or g['start_wdl']!=2:continue
  b=chess.Board(g['start'])
  for j,m in enumerate(g['moves']):
   nxt=g['moves'][j+1]['wdl_attacker'] if j+1<len(g['moves']) else g['final_wdl']
   if m['attacker_turn'] and m['wdl_attacker']==2 and nxt is not None and nxt<2:
    critical.append((g,b.copy(),m,nxt));break
   b.push(b.parse_uci(m['uci']))
assert len(critical)==8
allboards=[];rows=[];keys=set()
with chess.syzygy.open_tablebase(str(here/'tb'),load_wdl=True,load_dtz=True) as tb,chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=30) as eng:
 configure(eng,net)
 for i,(g,b,m,w) in enumerate(critical):
  at=g['attacker'];assert b.turn==at;keys.add(orbit(b))
  row={'source_start':g['start_id'],'source_budget':g['budget'],'source_move':m['uci'],'source_after_wdl':w,'fen':b.fen(),'alternatives':[],'research':[]}
  for move in b.legal_moves:
   c=b.copy();c.push(move);keys.add(orbit(c));wdl,dtz=oracle(tb,c,at);assert wdl is not None
   row['alternatives'].append({'move':move.uci(),'after_wdl':wdl,'after_dtz':dtz});allboards.append(c.fen())
  assert any(x['after_wdl']==2 for x in row['alternatives'])
  for n in (10000,20000,40000,100000,200000):
   q=eng.play(b,chess.engine.Limit(nodes=n),game=f'critical-{i}-{n}',info=chess.engine.INFO_ALL);nn,cp,depth,aligned=telemetry(q.info,q.move,n);c=b.copy();c.push(q.move);w2,d2=oracle(tb,c,at);row['research'].append({'budget':n,'move':q.move.uci(),'wdl':w2,'nodes':nn,'cp':cp,'depth':depth,'aligned':aligned})
  rows.append(row)
# Fresh raw static eval at each child. Score convention child STM, invert toward studied side.
cmd=['uci','setoption name EvalFile value '+str(net),'isready']
for f in allboards:cmd+=['position fen '+f,'eval']
cmd+=['quit']
out=subprocess.run([str(exe)],input='\n'.join(cmd)+'\n',text=True,capture_output=True,check=True,timeout=60).stdout
assert 'EvalFile loaded: hidden 768' in out
values=[-int(x) for x in re.findall(r'info string eval (-?\d+) \(side to move, NNUE\)',out)];assert len(values)==len(allboards)
it=iter(values);summary=collections.Counter()
for row in rows:
 for a in row['alternatives']:a['raw_attacker_cp']=next(it)
 safe=[a['raw_attacker_cp'] for a in row['alternatives'] if a['after_wdl']==2];bad=[a['raw_attacker_cp'] for a in row['alternatives'] if a['after_wdl']<2];src=next(a for a in row['alternatives'] if a['move']==row['source_move'])
 row['best_safe_cp']=max(safe);row['best_bad_cp']=max(bad);summary['source_move_static_ge_best_safe']+=src['raw_attacker_cp']>=max(safe);summary['any_bad_static_ge_best_safe']+=max(bad)>=max(safe);summary['safe_static_strictly_preferred']+=max(safe)>max(bad)
 for z in row['research']:summary[f"cold_{z['budget']}_preserve"]+=z['wdl']==2
keysfile=here/'practical-critical-eval-only.hex';keysfile.write_text(''.join(k.hex()+'\n' for k in sorted(keys)))
raw=here/'practical-critical-raw.json';raw.write_text(json.dumps(rows,indent=2,sort_keys=True)+'\n')
report={'scope':'EVAL_ONLY','critical_game_events':len(rows),'unique_root_orbits':len({orbit(chess.Board(x['fen'])) for x in rows}),'alternatives':len(allboards),'raw_sha':sha(raw),'keys_count':len(keys),'keys_sha':sha(keysfile),'summary':dict(summary),'warning':'Repeated events across budgets may share roots. Raw child static ranking not minimax value. Cold engine history differs; do not infer direct causal proof. Syzygy evaluation only.'}
(here/'practical-critical-summary.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report,indent=2))
