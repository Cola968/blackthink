"""Posthoc paired threshold diagnostic on theoretical KPK draws, not a primary Elo test."""
import json,numpy as np,pathlib
p=pathlib.Path(__file__).resolve().parent;r={};rng=np.random.default_rng(202612255701)
for name,fn,oracle in [('real','ORACLE-TECHNICAL-ROWS.jsonl','theoretical_pawn_win'),('synthetic','SYNTHETIC-ORACLE-TECHNICAL-ROWS.jsonl','oracle')]:
 rows=[json.loads(l) for l in (p/fn).open()]; draw=[a for a in rows if a[oracle]==0];n=len(draw)
 out={'n_total':len(rows),'n_draw':n,'n_win':len(rows)-n,'zero_move_loss_exact_one_sided_95_upper_pct':100*(1-.05**(1/len(rows))),'oracle_draw_abs_cp_threshold_100':{str(d):sum(abs(x[str(d)]['cp_pawn_perspective'])>=100 for x in draw) for d in (40000,160000,400000)}}
 for a,b in [(160000,40000),(400000,40000),(400000,160000)]:
  delta=np.array([100*(int(abs(x[str(a)]['cp_pawn_perspective'])>=100)-int(abs(x[str(b)]['cp_pawn_perspective'])>=100)) for x in draw]);bs=delta[rng.integers(0,n,(10000,n))].mean(axis=1);out[f'{a}-{b}']={'delta_pp':float(delta.mean()),'paired95':np.quantile(bs,[.025,.975]).tolist(),'improved':int(sum(delta<0)),'worsened':int(sum(delta>0))}
 r[name]=out
(p/'DRAW-CP-COMPARISON.json').write_text(json.dumps(r,indent=2,sort_keys=True))
