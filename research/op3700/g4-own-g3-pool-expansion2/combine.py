"""Combine only already verified novel pools; never reintroduce the old production pool."""
import argparse,collections,hashlib,json,pathlib
import chess,numpy as np
from verify_night_selfplay import orbit,sha
N=pathlib.Path('blackthink-audit/ram72/night').resolve();E=N/'g4-own-g3-sensible-pool-expansion-20261230';D=N/'g4-own-g3-sensible-pool-expansion2-20261230'
U=N/'g4-known-union-post-generated-smoke-20261230/known-all-digests.u64';U_SHA='0c9a906f11b848dadba2169a87936e8e96871dfec1f58071561cdbf532aa7720'
def ck(x,m):
 if not x:raise RuntimeError(m)
def jd(p):return json.loads(p.read_bytes())
def hit(a,k):
 q=int.from_bytes(hashlib.sha256(k).digest()[:8],'little');i=int(np.searchsorted(a,np.uint64(q)));return i<len(a)and int(a[i])==q
def main():
 P=argparse.ArgumentParser();P.add_argument('--new-receipt-sha',required=True);P.add_argument('--out',type=pathlib.Path,required=True);a=P.parse_args();ck(not a.out.exists(),'fresh out')
 old=E/'novel-pool';new=D/'novel-pool';r1=jd(old/'receipt.json');r2=jd(new/'receipt.json')
 ck(sha(old/'receipt.json')=='06dd1219bc9c782c57273e6598b25279d72122c0399a5c08af6134a1a5b84066'and sha(new/'receipt.json')==a.new_receipt_sha,'pool receipts')
 ck(sha(U)==U_SHA and r1['known_digest_sha']==r2['known_digest_sha']==U_SHA,'current known union')
 ck(r1['engine_sha']==r2['engine_sha']=='2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa'and r1['net_sha']==r2['net_sha']=='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1','same own G3')
 ck(r1['source_kind']==r2['source_kind']=='OWN_G3_NEAR_BEST_PREFIX_GENERATION'and r1['pool_count']==1189,'prior identity')
 p1=jd(E/'prereq-receipt.json');p2=jd(D/'prereq-receipt.json');ck(sha(E/'extra-source-exclusions.hex')==p1['extra_exclusion_sha']==r1['extra_source_exclusion_sha'] and sha(D/'extra-source-exclusions.hex')==p2['extra_exclusion_sha']==r2['extra_source_exclusion_sha'],'extra pins')
 ex1={bytes.fromhex(x)for x in(E/'extra-source-exclusions.hex').read_text().splitlines()};ex2={bytes.fromhex(x)for x in(D/'extra-source-exclusions.hex').read_text().splitlines()};arr=np.memmap(U,dtype='<u8',mode='r')
 groups=[];allpaths=[];roots=[];opens=[];gids=[];seeds=[]
 for p,r,extra in [(old,r1,ex1),(new,r2,ex2)]:
  ck(sha(p/'pool.jsonl')==r['pool_sha'],'pool bytes');rs=[json.loads(l)for l in(p/'pool.jsonl').open()];ck(len(rs)==r['pool_count'],'pool count');xpaths=set()
  for z in rs:
   b=chess.Board()
   for i,u in enumerate(z['prefix'],1):
    b.push(b.parse_uci(u))
    if i>=12:
     k=orbit(b);ck(not hit(arr,k)and k not in extra,'protected full path');xpaths.add(k)
   ck(b.fen()==z['fen']and orbit(b).hex()==z['feature_orbit']and len(z['prefix'])==z['ply']and 16<=z['ply']<=20 and abs(z['own_root_cp'])<=150,'root replay')
  allpaths.append(xpaths);roots.append({z['feature_orbit']for z in rs});opens.append({tuple(z['prefix'][:16])for z in rs});gids.append({z['gid']for z in rs});seeds.append({z['original_seed']for z in rs})
  ck(all(len(v[-1])==len(rs)for v in(roots,opens,gids,seeds)),'within pool uniqueness');groups.append(rs)
 ck(not any(x[0]&x[1]for x in(allpaths,roots,opens,gids,seeds)),'cross-pool overlap')
 ans=sorted(groups[0]+groups[1],key=lambda z:hashlib.sha256(('G4-OWN-PREFIX-20261230-FINAL-EXPANSION:'+str(z['original_seed'])).encode()).hexdigest())
 a.out.mkdir();fp=a.out/'pool.jsonl';fp.write_text(''.join(json.dumps(z,sort_keys=True,separators=(',',':'))+'\n'for z in ans))
 receipt=dict(status='OWN_G3_MID_PREFIX_POOL_QUARANTINE_ONLY_NO_TRAINING'if r2['status']=='OWN_G3_MID_PREFIX_POOL_QUARANTINE_ONLY_NO_TRAINING' else'BLOCK_UNDERFILLED_OWN_G3_POOL',source_kind='OWN_G3_NEAR_BEST_PREFIX_GENERATION',known_digest_sha=U_SHA,pool_sha=sha(fp),pool_count=len(ans),target_2300_met=len(ans)>=2300,source_gid_count=len(ans),root_orbits=len(ans),unique_first16_openings=len(ans),prior_novel_count=len(groups[0]),second_novel_count=len(groups[1]),prior_novel_receipt_sha=sha(old/'receipt.json'),second_novel_receipt_sha=sha(new/'receipt.json'),prior_production_pool_receipt_sha=p1['prior_production_pool_receipt_sha'],prior_full_pool_receipt_sha=p1['prior_full_pool_receipt_sha'],new_eval_key_sha=p2['new_eval_key_sha'],prior_extra_source_exclusion_sha=r1['extra_source_exclusion_sha'],second_extra_source_exclusion_sha=r2['extra_source_exclusion_sha'],cross_pool_path_overlap=0,cross_pool_root_overlap=0,cross_pool_first16_overlap=0,cross_pool_gid_overlap=0,engine_sha=r1['engine_sha'],net_sha=r1['net_sha'],actual_native_nodes=r1['actual_native_nodes']+r2['actual_native_nodes'],attempts=r1['attempts']+r2['attempts'],ply_distribution=dict(collections.Counter(z['ply']for z in ans)),limitations='Prospective only; own low-budget near-best source from four bounded tranches, no source output labels, previous production pool excluded and not part of this combined pool. All prior source/EVAL paths checked from ply12. Final prospective rebind to latest known digest union and smoke required before 01:00 production.')
 (a.out/'receipt.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n');print(json.dumps(receipt,sort_keys=True))
if __name__=='__main__':main()

