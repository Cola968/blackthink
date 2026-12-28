#!/usr/bin/env python3
"""Frozen *candidate-only* identity selection for future matched A/B/C; no training export."""
import argparse,collections,hashlib,json,pathlib,time
import chess
from pilot import key,pack
P=pathlib.Path
SEED=b'BT-EXT-PLAN-25000-20261228-v1\x00'
QUOTAS={'opening_like':1875,'mid':7500,'end':3125}
def h(p):
 with P(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def canon(x):return json.dumps(x,separators=(',',':'),sort_keys=True)
def orbit(b):return min(key(pack(v,0,0)) for v in (b,b.mirror(),b.transform(chess.flip_horizontal),b.mirror().transform(chess.flip_horizontal))).hex()
def cluster(x):return canon([x['strata']['material'],x['strata']['pawn_structure']])
def cpband(cp):
 v=abs(cp)
 return '0' if v==0 else '1-49' if v<50 else '50-99' if v<100 else '100-199' if v<200 else '200-399' if v<400 else '400+'
def tier(s):
 return 'deep_only' if 'deep_without' in s else 'alternate_quiet' if 'stable_score_different' in s else 'conservative' if 'conservative' in s else None
def allocate(counts,q):
 n=sum(counts.values());assert 0<=q<=n and n>0
 alloc={k:v*q//n for k,v in counts.items()};r=q-sum(alloc.values())
 for k in sorted(counts,key=lambda k:(-(counts[k]*q%n),k))[:r]:alloc[k]+=1
 assert sum(alloc.values())==q and all(0<=v<=counts[k] for k,v in alloc.items());return alloc

def main(a):
 t=time.monotonic(); inp=P(a.input); audit=P(a.audit); out=P(a.output); report=P(a.report)
 if out.exists() or report.exists() or inp.stat().st_size>256*1024**2:raise ValueError('input or output cap')
 if h(inp)!=a.input_sha or h(audit)!=a.audit_sha:raise ValueError('digest gate')
 aud=json.loads(audit.read_text());assert len(aud['rows'])==256 and aud['trainable_rows']==0
 ao={orbit(chess.Board(r['source']['fen4']+' 0 1')) for r in aud['rows']};ac={cluster(r['source']) for r in aud['rows']};assert len(ao)==len(ac)==256
 pool=collections.defaultdict(list);counts=collections.Counter();excluded=collections.Counter();seen=set();n=0
 with inp.open('rb') as f:
  while True:
   off=f.tell();line=f.readline()
   if not line:break
   n+=1
   if n>140520:raise ValueError('row cap')
   x=json.loads(line);b=x['balanced_selection'];g=b['geometric_orbit_key'];assert g not in seen;seen.add(g)
   if g in ao:excluded['teacher_orbit']+=1;continue
   if cluster(x) in ac:excluded['teacher_material_pawn_cluster']+=1;continue
   ph=x['strata']['phase']; side=x['fen4'].split()[1];assert ph in QUOTAS and side in ('w','b')
   k=tier(b['source_kind']);assert k is not None
   cp=cpband(x['original_cp_white']);dep='40+' if x['selection']['depth']>=40 else '<40';nodes='5m+' if x['selection']['knodes']>=5000 else '<5m'
   stratum=(ph,side,k,cp,dep,nodes);counts[stratum]+=1
   digest=hashlib.sha256(line).hexdigest();priority=hashlib.sha256(SEED+bytes.fromhex(g)).hexdigest()
   pool[stratum].append((priority,n,off,digest,g))
 assert n==140520
 quota={}
 for ph,q in QUOTAS.items():
  for side in ('w','b'):
   part={k:v for k,v in counts.items() if k[:2]==(ph,side)};quota.update(allocate(part,q))
 chosen=[]
 for k,v in quota.items():
  for _,row,off,digest,g in sorted(pool[k])[:v]:chosen.append((row,off,digest,g,k))
 assert len(chosen)==25000 and len({r[3] for r in chosen})==25000 and not (ao & {r[3] for r in chosen})
 with out.open('x') as f:
  for row,off,digest,g,k in sorted(chosen):f.write(canon({'candidate_row':row,'byte_offset':off,'candidate_line_sha256':digest,'geometric_orbit_key':g,'stratum':k})+'\n')
 # Read back and verify the actual output against the source, excluding all known pilot audit groups.
 final=collections.Counter();orbits=set();clusters=set()
 with inp.open('rb') as f:
  for l in out.open():
   z=json.loads(l);f.seek(z['byte_offset']);raw=f.readline();assert hashlib.sha256(raw).hexdigest()==z['candidate_line_sha256'];x=json.loads(raw);g=x['balanced_selection']['geometric_orbit_key'];c=cluster(x);assert g==z['geometric_orbit_key'] and g not in ao and g not in orbits and c not in ac;orbits.add(g);clusters.add(c);final[tuple(z['stratum'])]+=1
 assert final==collections.Counter({k:v for k,v in quota.items() if v}) and len(orbits)==25000
 result={'schema':'BT_EXT_PILOT_IDENTITY_PLAN_V1','status':'QUARANTINE_NO_TRAINING','source_sha256':a.input_sha,'teacher_plan_sha256':a.audit_sha,'seed':SEED.hex(),'source_rows':n,'excluded_known_teacher_plan':dict(excluded),'excluded_teacher_orbits':len(ao),'excluded_teacher_clusters':len(ac),'candidate_rows':25000,'unique_orbits':len(orbits),'unique_clusters':len(clusters),'candidate_plan_sha256':h(out),'eligible_strata':{canon(k):v for k,v in counts.items()},'selected_strata':{canon(k):v for k,v in final.items()},'phase_quota':{'opening_like':3750,'mid':15000,'end':6250},'stm_quota':{'w':12500,'b':12500},'trainable_rows':0,'global_holdout_verified':False,'normalization_verified':False,'own_data_match_verified':False,'notes':'Preregistered identity plan only. External B/C positions match; A requires same-size clean own control. This excludes the frozen 256 pilot audit orbits and material/pawn clusters, NOT all historical holdouts. Full holdout, external label normalization, own corpus and checkpoint admissibility remain mandatory; if any selected identity fails, protocol must replan before any result is viewed. No data labels, weights, trainer execution or BTD export.' ,'elapsed_seconds':round(time.monotonic()-t,3)}
 report.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if not k.endswith('_strata')},sort_keys=True))
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for arg in ('input','input-sha','audit','audit-sha','output','report'):p.add_argument('--'+arg,required=True)
 main(p.parse_args())
