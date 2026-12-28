#!/usr/bin/env python3
"""Independent exact-source premium quarantine quality audit, not admission."""
import argparse,collections,hashlib,json,pathlib,statistics,time
import chess
from pilot import pack,key,sha

def pct(a,p):
 if not a:return None
 a=sorted(a);return a[round((len(a)-1)*p)]
def stats(a):return {'n':len(a),'min':min(a) if a else None,'p10':pct(a,.1),'median':pct(a,.5),'p90':pct(a,.9),'max':max(a) if a else None}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',required=True,type=pathlib.Path);p.add_argument('--input-sha',required=True);p.add_argument('--output',required=True,type=pathlib.Path);a=p.parse_args();t=time.monotonic()
 if a.output.exists() or a.input.stat().st_size>256*1024**2 or sha(a.input)!=a.input_sha:raise ValueError('input gate')
 exact=set();fens=set();orbit={};dup=collections.Counter();phase=collections.Counter();kinds=collections.Counter();group=collections.defaultdict(lambda:collections.defaultdict(list));comp=collections.Counter();cp_spans=[];n=0
 for line in a.input.open('rb'):
  n+=1
  if n>100000:raise ValueError('row cap')
  r=json.loads(line); b=chess.Board(r['fen4']+' 0 1'); f=' '.join(b.fen(en_passant='fen').split()[:4]); k=key(pack(b,0,0)); assert b.is_valid() and k.hex()==r['network_key'] and f==r['fen4']; assert k not in exact and f not in fens
  exact.add(k); fens.add(f); ph=r['strata']['phase'];kind=r['balanced_selection']['source_kind'];phase[ph]+=1;kinds[kind]+=1
  cp=r['original_cp_white'];assert r['projected_cp_stm']==(cp if b.turn else -cp)
  # Conservative leakage orbit: these geometric projections aren't a proven equivalence of chess rules or model labels.
  variants=[k,key(pack(b.mirror(),0,0)),key(pack(b.transform(chess.flip_horizontal),0,0)),key(pack(b.mirror().transform(chess.flip_horizontal),0,0))]
  canon=min(variants)
  if canon in orbit:
   old=orbit[canon];dup[ph]+=1;cp_spans.append(abs(r['projected_cp_stm']-old[0]))
  else:orbit[canon]=(r['projected_cp_stm'],ph)
  vals=[1,3,3,5,9,0];mat=r['strata']['material'];d=sum(x*y for x,y in zip(mat[0],vals))-sum(x*y for x,y in zip(mat[1],vals))
  if d and abs(cp)<=100:comp['near_equal_material_imbalance']+=1;comp['phase_'+ph]+=1;comp['abs_material_diff_'+str(min(abs(d),5))]+=1
  if d and ((d<0 and cp>=0) or (d>0 and cp<=0)):comp['material_down_not_negative_external_cp']+=1
  g=group[ph+'|'+kind];m=r['selection'];g['abs_cp'].append(abs(cp));g['depth'].append(m['depth']);g['knodes'].append(m['knodes']);g['pv_plies'].append(len(m['pv'].split()))
  if isinstance(m.get('comparison_cp'),int):g['abs_depth_score_delta'].append(abs(cp-m['comparison_cp']))
 if n!=100000:raise ValueError('incomplete')
 out={'status':'QUARANTINE_DESCRIPTIVE_ONLY','source_sha256':a.input_sha,'rows':n,'exact_unique_network':len(exact),'exact_unique_fen4':len(fens),'conservative_symmetry_orbits':len(orbit),'additional_symmetry_orbit_members':n-len(orbit),'symmetry_duplicates_by_phase':dict(dup),'projected_stm_disagreement_cp_in_orbits':stats(cp_spans),'phase':dict(phase),'source_kind':dict(kinds),'compensation_proxy':dict(comp),'metrics_by_phase_kind':{k:{m:stats(v)for m,v in g.items()}for k,g in group.items()},'notes':'Mirror/color projections are conservative leakage-control proxies, not proof of chess-state or NNUE equivalence; no protected key set, teacher normalization, actual strength or full history tested. Near-equal unequal-material or compensating-sign are descriptive proxies only. Original quarantine file unchanged and no trainability implied.','trainable_rows':0,'elapsed_seconds':round(time.monotonic()-t,3)}
 a.output.write_text(json.dumps(out,sort_keys=True,indent=2)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='metrics_by_phase_kind'},sort_keys=True))
if __name__=='__main__':main()
