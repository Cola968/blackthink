import json,pathlib,collections
import chess
from verify_night_selfplay import orbit,sha
N=pathlib.Path('blackthink-audit/ram72/night').resolve();D=N/'g4-own-g3-sensible-pool-20261230';E=N/'g4-own-g3-sensible-pool-expansion-20261230';O=N/'g4-own-g3-sensible-pool-expansion2-20261230'
U=N/'g4-known-union-post-generated-smoke-20261230/known-all-digests.u64';U_SHA='0c9a906f11b848dadba2169a87936e8e96871dfec1f58071561cdbf532aa7720'
def ck(x,m):
 if not x:raise RuntimeError(m)
def jd(p):return json.loads(p.read_bytes())
def main():
 pr=E/'prereq-receipt.json';ck(sha(pr)=='105322a12942912bd3a98df65436b8b2bffd598d9af7825e8e06314cbe1825ea','prior prereq');r=jd(pr)
 ck(sha(U)==U_SHA and r['known_digest_sha']==U_SHA,'current known union pin')
 ev=E/'new-eval-only-extra.hex';ck(sha(ev)==r['new_eval_key_sha']=='a900eef6345c81382c48560eb95a1e52471917d652e922497b07b747a3540aa8','new EVAL source union')
 for p,h in r['new_eval_sources'].items():ck(sha(pathlib.Path(p))==h,'exact new EVAL sources')
 oldp=D/'final-pool';prod=D/'production-pool';nov=E/'novel-pool'
 ck(sha(oldp/'receipt.json')==r['prior_full_pool_receipt_sha']and sha(prod/'receipt.json')==r['prior_production_pool_receipt_sha']and sha(nov/'receipt.json')=='06dd1219bc9c782c57273e6598b25279d72122c0399a5c08af6134a1a5b84066','prior pool receipts')
 ck(sha(oldp/'pool.jsonl')==r['prior_full_pool_sha']and sha(prod/'pool.jsonl')==r['prior_production_pool_sha']and sha(nov/'pool.jsonl')=='c659454fb2bcf4ccf3488db812263d0124290e16215db81f3b8fd5f47c97fe46','prior pool hashes')
 old=[json.loads(l)for l in(oldp/'pool.jsonl').open()];nv=[json.loads(l)for l in(nov/'pool.jsonl').open()];ck(len(old)==1193 and len(nv)==1189,'prior pools')
 allrows=old+nv;ck(len({x['gid']for x in allrows})==len({x['feature_orbit']for x in allrows})==len({tuple(x['prefix'][:16])for x in allrows})==2382,'prior pools disjoint')
 paths=set();oldpaths=set();novpaths=set()
 for x in allrows:
  b=chess.Board()
  for i,u in enumerate(x['prefix'],1):
   b.push(b.parse_uci(u))
   if i>=12:
    k=orbit(b).hex();paths.add(k);(oldpaths if x['gid']<3999200000 else novpaths).add(k)
  ck(b.fen()==x['fen']and orbit(b).hex()==x['feature_orbit'],'prior legal root')
 ck(not(oldpaths&novpaths),'old/current novelty full path overlap')
 old_attempts=set();old_seeds=set();pin={}
 for p,sub in [(D,'raw'),(D,'tranche2/raw'),(E,'tranche1/raw'),(E,'tranche2/raw')]:
  t=p/sub/'terminal.json';tx=jd(t);ck(tx['codes']==[0,0]and tx['failure']is None,'previous terminal')
  pin[str(t)]=sha(t)
  for n,h in tx['files'].items():ck(sha(p/sub/n)==h,'raw prior pin')
  for cpu in (4,5):
   for l in(p/sub/f'worker-{cpu}.jsonl').open():
    x=json.loads(l)
    if x['event']=='attempt':old_attempts.add(x['gid']);old_seeds.add(x['seed'])
 ck(len(old_attempts)==len(old_seeds)==7200,'all prior namespaces')
 ng=set(range(3999400000,3999401800))|set(range(3999500000,3999501800));ns=set(range(202612309820400000,202612309820401800))|set(range(202612309820500000,202612309820501800))
 ck(len(ng)==len(ns)==3600 and not(ng&old_attempts)and not(ns&old_seeds),'new namespaces')
 held=set(map(int,(N/'g4-h40-depth-stability-20261230/freeze/eval-only-source-gids.txt').read_text().splitlines()))
 for path,h in jd(N/'g4-mid-prefix-pool-smoke-20261230/receipt.json')['hold_gid_sources'].items():
  p=pathlib.Path(path);ck(sha(p)==h,'hold pin');held.update(map(int,p.read_text().splitlines()))
 p=N/'g4-smoke-source-whole-holds-20261230/source-gids.txt';ck(sha(p)=='d8bb0c4960390fdd47ac68cc034bcdda2d3de2993db6e836d2958da8737ce69c','smoke hold');held.update(map(int,p.read_text().splitlines()));ck(not(ng&held),'held IDs')
 evals=set(ev.read_text().splitlines());extra=evals|paths
 (O/'prior-source-paths-ge12.hex').write_text(''.join(sorted(x+'\n'for x in paths)))
 (O/'new-eval-only-extra.hex').write_text(''.join(sorted(x+'\n'for x in evals)))
 (O/'extra-source-exclusions.hex').write_text(''.join(sorted(x+'\n'for x in extra)))
 out=dict(status='FROZEN_SECOND_OWN_SOURCE_EXPANSION_NOT_PRODUCTION',known_digest_sha=U_SHA,prior_full_pool_receipt_sha=r['prior_full_pool_receipt_sha'],prior_production_pool_receipt_sha=r['prior_production_pool_receipt_sha'],prior_novel_pool_receipt_sha=sha(nov/'receipt.json'),prior_novel_pool_sha=sha(nov/'pool.jsonl'),prior_prereq_sha=sha(pr),prior_raw_terminals=pin,prior_source_path_count=len(paths),prior_source_path_sha=sha(O/'prior-source-paths-ge12.hex'),old_path_count=len(oldpaths),novel_path_count=len(novpaths),new_eval_key_count=len(evals),new_eval_key_sha=sha(O/'new-eval-only-extra.hex'),extra_exclusion_count=len(extra),extra_exclusion_sha=sha(O/'extra-source-exclusions.hex'),prior_attempt_gid_count=len(old_attempts),new_gid_ranges=[[3999400000,3999401799],[3999500000,3999501799]],new_seed_ranges=[[202612309820400000,202612309820401799],[202612309820500000,202612309820501799]],held_gid_count=len(held),scope='Prior source keys excluded from fresh generation, NOT EVAL_ONLY. New source generation only. No labels/training.')
 (O/'prereq-receipt.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n');print(json.dumps(out,sort_keys=True))
if __name__=='__main__':main()

