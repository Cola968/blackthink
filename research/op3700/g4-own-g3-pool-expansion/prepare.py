import hashlib,json,pathlib,collections
import chess
from verify_night_selfplay import orbit,sha
N=pathlib.Path('blackthink-audit/ram72/night').resolve();D=N/'g4-own-g3-sensible-pool-20261230';O=N/'g4-own-g3-sensible-pool-expansion-20261230'
U=N/'g4-known-union-post-generated-smoke-20261230/known-all-digests.u64';U_SHA='0c9a906f11b848dadba2169a87936e8e96871dfec1f58071561cdbf532aa7720'
E1=N.parent/'endgame/pawn-king-tempo-rfp-20261230/root-depth-and-pawn-source-eval-only-orbits.hex';E1_SHA='3e1babae9537b45e7109933c20a594386a642afb10c12c8a01fee4a4b7b48d67'
E2=N/'g4-h40-warm-replay-20261230/audit/combined-depth-and-warm-eval-only-orbits.hex';E2_SHA='56d0265687e8ac771288b3072bc4f21eac3d973f17a0ac69d0a02c168312a61f'
def jd(p):return json.loads(p.read_bytes())
def ck(v,m):
 if not v:raise RuntimeError(m)
def main():
 ck(sha(U)==U_SHA and sha(E1)==E1_SHA and sha(E2)==E2_SHA,'current known/EVAL pins')
 p=D/'final-pool';q=D/'production-pool'
 ck(sha(p/'receipt.json')=='4319bdc81fdbbcd85aa6c8ed9c776ce492fd9f4b4250702d0ad47e2ffa707f35'and sha(q/'receipt.json')=='9d5d92eacf9a0a2c8aeb92ecb67bbe39c80b6ad9f4589ef0aa023b50322830de','prior receipts')
 a=jd(p/'receipt.json');b=jd(q/'receipt.json');ck(sha(p/'pool.jsonl')==a['pool_sha']and sha(q/'pool.jsonl')==b['pool_sha'],'prior pool files')
 old=[json.loads(l)for l in(p/'pool.jsonl').open()];prod=[json.loads(l)for l in(q/'pool.jsonl').open()]
 ck(len(old)==1193 and len(prod)==1187,'prior rows')
 oldids={x['gid']:x for x in old};ck(all(oldids[x['gid']]==x for x in prod),'production subset')
 paths=set();roots=set();openings=set()
 for x in old:
  b0=chess.Board()
  for i,u in enumerate(x['prefix'],1):
   b0.push(b0.parse_uci(u))
   if i>=12:paths.add(orbit(b0).hex())
  ck(b0.fen()==x['fen']and orbit(b0).hex()==x['feature_orbit'],'prior legal root')
  roots.add(x['feature_orbit']);openings.add(tuple(x['prefix'][:16]))
 ck(len(roots)==len(openings)==1193,'old unique roots/openings')
 old_attempts=set();old_seeds=set();old_pins={}
 for sub in ('raw','tranche2/raw'):
  t=D/sub/'terminal.json';tx=jd(t);ck(tx['codes']==[0,0]and tx['failure']is None,'old terminal')
  old_pins[str(t)]=sha(t)
  for n,h in tx['files'].items():ck(sha(D/sub/n)==h,'old raw pin')
  for cpu in (4,5):
   for l in(D/sub/f'worker-{cpu}.jsonl').open():
    x=json.loads(l)
    if x['event']=='attempt':old_attempts.add(x['gid']);old_seeds.add(x['seed'])
 ck(len(old_attempts)==len(old_seeds)==3600,'old attempts')
 newg=set(range(3999200000,3999201800))|set(range(3999300000,3999301800));news=set(range(202612309820200000,202612309820201800))|set(range(202612309820300000,202612309820301800))
 ck(len(newg)==len(news)==3600 and not(newg&old_attempts)and not(news&old_seeds),'new namespaces')
 held=set()
 for l in (N/'g4-h40-depth-stability-20261230/freeze/eval-only-source-gids.txt').read_text().splitlines():held.add(int(l))
 for path,h in jd(N/'g4-mid-prefix-pool-smoke-20261230/receipt.json')['hold_gid_sources'].items():
  p0=pathlib.Path(path);ck(sha(p0)==h,'old gid hold pin');held.update(map(int,p0.read_text().splitlines()))
 p0=N/'g4-smoke-source-whole-holds-20261230/source-gids.txt';ck(sha(p0)=='d8bb0c4960390fdd47ac68cc034bcdda2d3de2993db6e836d2958da8737ce69c','smoke hold pin');held.update(map(int,p0.read_text().splitlines()));ck(not(newg&held),'held gid overlap')
 e1=set(E1.read_text().splitlines());e2=set(E2.read_text().splitlines());ck(len(e1)==44487 and len(e2)==47299,'EVAL key counts')
 evals=e1|e2;extra=evals|paths
 (O/'prior-source-paths-ge12.hex').write_text(''.join(sorted(x+'\n'for x in paths)))
 (O/'new-eval-only-extra.hex').write_text(''.join(sorted(x+'\n'for x in evals)))
 (O/'extra-source-exclusions.hex').write_text(''.join(sorted(x+'\n'for x in extra)))
 r=dict(status='FROZEN_NEW_OWN_SOURCE_EXPANSION_NOT_PRODUCTION',known_digest_sha=U_SHA,prior_full_pool_receipt_sha=sha(p/'receipt.json'),prior_production_pool_receipt_sha=sha(q/'receipt.json'),prior_full_pool_sha=a['pool_sha'],prior_production_pool_sha=b['pool_sha'],prior_raw_terminals=old_pins,prior_source_path_count=len(paths),prior_source_path_sha=sha(O/'prior-source-paths-ge12.hex'),new_eval_key_count=len(evals),new_eval_key_sha=sha(O/'new-eval-only-extra.hex'),new_eval_sources={str(E1):E1_SHA,str(E2):E2_SHA},extra_exclusion_count=len(extra),extra_exclusion_sha=sha(O/'extra-source-exclusions.hex'),prior_attempt_gid_count=len(old_attempts),new_gid_ranges=[[3999200000,3999201799],[3999300000,3999301799]],new_seed_ranges=[[202612309820200000,202612309820201799],[202612309820300000,202612309820301799]],held_gid_count=len(held),scope='Extra source keys are NOT EVAL_ONLY; separate from actual EVAL keys. All fresh source paths from ply12 checked against both. No labels/training.')
 (O/'prereq-receipt.json').write_text(json.dumps(r,sort_keys=True,indent=2)+'\n');print(json.dumps(r,sort_keys=True))
if __name__=='__main__':main()

