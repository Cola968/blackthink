"""Build deterministic ordinary own G3 opening prefixes from fully verified V2.
Only after sealed sample and final known digest supplemented. No engine/search.
"""
import argparse,collections,hashlib,json,pathlib,random,time
import chess,numpy as np
from verify_night_selfplay import orbit,sha
# Transform rank masks and compact nibble stream with exact horizontal/vertical
# reorder; compare complete packed byte rows lexicographically.
REV=np.array([int(f"{i:08b}"[::-1],2) for i in range(256)],dtype=np.uint8)
PC=np.array([i.bit_count() for i in range(256)],dtype=np.int16)
J=np.arange(32,dtype=np.int16)[None,:]
def canon(raw):
 occ=raw[:,:8]; packed_n=raw[:,8:24]; side=raw[:,27]
 assert np.all(side<=1)
 n=PC[occ].sum(axis=1).astype(np.int16);assert np.all(n<=32)
 cs=np.cumsum(PC[occ],axis=1,dtype=np.int16)
 pieces=np.empty((len(raw),32),dtype=np.uint8);pieces[:,::2]=packed_n&15;pieces[:,1::2]=packed_n>>4
 valid=J<n[:,None]
 assert np.all(pieces[valid]<12) and np.all(pieces[~valid]==0)
 # H source index within same rank reversed; J beyond n masked
 rank=(J[:,:,None]>=cs[:,None,:]).sum(axis=2)
 ix=np.minimum(rank,7)
 ends=np.take_along_axis(cs,ix,axis=1)
 starts=np.take_along_axis(cs,np.maximum(ix-1,0),axis=1)
 starts=np.where(ix==0,0,starts)
 hi=np.clip(starts+ends-1-J,0,31)
 di=np.clip(n[:,None]-1-J,0,31)
 vi=np.take_along_axis(hi,di,axis=1)
 out=np.concatenate([occ,packed_n,side[:,None]],axis=1)
 for o,indices,swap in [(REV[occ],hi,False),(occ[:,::-1],vi,True),(REV[occ[:,::-1]],di,True)]:
  p=np.take_along_axis(pieces,indices,axis=1)
  if swap:p=np.where(p<6,p+6,p-6)
  p=np.where(valid,p,0).astype(np.uint8)
  v=np.concatenate([o,p[:,::2]+(p[:,1::2]<<4),(side^int(swap))[:,None]],axis=1)
  diff=v!=out; first=np.argmax(diff,axis=1)
  less=np.any(diff,axis=1)&(v[np.arange(len(v)),first]<out[np.arange(len(v)),first])
  out[less]=v[less]
 return out

def jd(p):return json.loads(p.read_bytes())
def hx(b):return hashlib.sha256(b).hexdigest()
def rank(seed):return hx(("G4-MID-POOL-v1:"+str(seed)).encode())
def dig(k):return int.from_bytes(hashlib.sha256(k).digest()[:8],"little")
def hit(arr,key):
 i=int(np.searchsorted(arr,np.uint64(dig(key))));return bool(i<len(arr) and arr[i]==dig(key))
def sanity(b):
 if b.is_check() or b.is_game_over(claim_draw=False) or len(b.piece_map())<26:return False
 vals={1:100,2:310,3:330,4:500,5:950,6:0}
 scores=[sum(vals[x.piece_type] for x in b.piece_map().values() if x.color==c)for c in (True,False)]
 if abs(scores[0]-scores[1])>300:return False
 for c in (True,False):
  if len(b.pieces(chess.QUEEN,c))!=1:return False
  rank0=0 if c else 7
  if b.king(c) not in [chess.square(i,rank0)for i in (2,4,6)]:return False
  minors=b.pieces(chess.KNIGHT,c)|b.pieces(chess.BISHOP,c)
  central=any(b.piece_at(chess.square(f,rank0+(1 if c else -1)))!=chess.Piece(chess.PAWN,c) for f in (3,4))
  developed=any(chess.square_rank(s)!=rank0 for s in minors)
  if not (central and developed):return False
 return True
def main():
 p=argparse.ArgumentParser();p.add_argument("--root",required=True,type=pathlib.Path);p.add_argument("--v2",required=True,type=pathlib.Path);p.add_argument("--v2-receipt-sha",required=True);p.add_argument("--union",required=True,type=pathlib.Path);p.add_argument("--union-sha",required=True);p.add_argument("--hold-gids",action="append",default=[],help="file::sha exact GID holds");p.add_argument("--supplement-proof",required=True,help="path::sha exact independently verified final V2 proof");p.add_argument("--out",required=True,type=pathlib.Path);p.add_argument("--target",type=int,default=4096);a=p.parse_args()
 t=time.monotonic();assert 1024<=a.target<=8192 and not a.out.exists()
 receipt=a.v2/"receipt.json";assert sha(receipt)==a.v2_receipt_sha
 v=jd(receipt);assert v["status"]=="V2_FINAL_KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING" and v["sealed_games"]==1000
 assert sha(a.union)==a.union_sha;union=np.memmap(a.union,dtype="<u8",mode="r");assert len(union)>0 and np.all(union[1:]>union[:-1])
 gids_file=a.v2/"sealed-source-gids.txt";assert sha(gids_file)==v["output"][gids_file.name]["sha256"]
 held={int(x)for x in gids_file.read_text().splitlines()};assert len(held)==1000;hold_pins={str(gids_file):sha(gids_file)}
 for arg in a.hold_gids:
  path,h=arg.rsplit("::",1);path=pathlib.Path(path);assert sha(path)==h;held.update(int(x)for x in path.read_text().splitlines());hold_pins[str(path)]=h
 proofp,proofsha=a.supplement_proof.rsplit("::",1);proofp=pathlib.Path(proofp);assert sha(proofp)==proofsha
 proof=jd(proofp);assert proof["status"]=="INDEPENDENT_V2_SUPPLEMENTAL_VERIFIED_NO_TRAINING" and proof["initial_kept"]==v["final_quarantine_rows"] and proof["final_known_overlap"]==0 and proof["final_sealed_overlap"]==0
 eligible=set();eligible_row_count=0
 for name,z in v["output"].items():
  if not name.endswith(".btd"):continue
  f=a.v2/name;assert sha(f)==z["sha256"] and f.stat().st_size==z["bytes"] and f.stat().st_size%32==0
  b=np.fromfile(f,dtype=np.uint8).reshape(-1,32)
  for i in range(0,len(b),16000):
   x=b[i:i+16000];keys=canon(x)
   vv=np.fromiter((dig(k)for k in keys),dtype="<u8",count=len(keys));ix=np.searchsorted(union,vv);ok=(ix>=len(union))|(union[np.minimum(ix,len(union)-1)]!=vv)
   eligible.update(map(int,np.ascontiguousarray(x[:,28:32]).view("<u4").ravel()[ok]));eligible_row_count+=int(ok.sum())
 assert eligible_row_count<=proof["final_kept"] and (a.union_sha!=proof["new_union_sha"] or eligible_row_count==proof["final_kept"])
 eligible-=held
 assert eligible
 # No selected outcome or previous eval score influences candidate rank. The
 # bounded sanity filters use the current own G3 root score, not game result.
 ranked=sorted(eligible,key=rank);consider=set(ranked[:max(a.target*4,8192)])
 candidates=[];stats=collections.Counter();sources=[]
 for meta in v["raw_inventory"]:
  f=a.root/"runs"/f"wave-{meta['wave']:03d}"/meta["worker"]
  rr=f/"receipt.json";ledger=f/"all-trajectories.jsonl"
  assert sha(rr)==meta["receipt_sha256"] and sha(ledger)==meta["ledger_sha256"]
  sources.append(dict(wave=meta["wave"],worker=meta["worker"],ledger_sha256=meta["ledger_sha256"],worker_receipt_sha256=meta["receipt_sha256"]))
  with ledger.open("rb")as rf:
   for lineidx,raw in enumerate(rf):
    g=json.loads(raw);gid=g["game_id"]
    if gid not in consider:continue
    assert gid not in held and g["eligibility"]=="NATURAL_ELIGIBLE" and g["scope"]=="QUARANTINE_ONLY" and g["fixture"]is False and g["initial_fen"]==chess.STARTING_FEN
    prefix=g["prefix"];moves=prefix+[q["uci"]for q in g["search"]]
    b=chess.Board();keys=[];options=[];early_hits=0
    for ply in range(min(20,len(moves))+1):
     k=orbit(b);protected=hit(union,k);keys.append(k)
     if ply<12:early_hits+=int(protected)
     # Root is own searched position; at least four actual G3 plies after original prefix.
     if 12<=ply<=20 and ply>=len(prefix)+4 and ply-len(prefix)<len(g["search"]):
      rec=g["search"][ply-len(prefix)]
      if protected or any(hit(union,x)for x in keys[12:]):stats["protected_after11"]+=1
      elif not sanity(b):stats["sanity_rejected"]+=1
      elif not(rec["aligned"] and type(rec["cp"])is int and abs(rec["cp"])<=200 and rec["completed_depth"]>0):stats["own_score_rejected"]+=1
      else:options.append(dict(gid=gid,original_seed=g["seed"],source_budget=g["budget"],wave=meta["wave"],worker=meta["worker"],line_index=lineidx,line_sha256=hx(raw),ledger_sha256=meta["ledger_sha256"],worker_receipt_sha256=meta["receipt_sha256"],original_prefix_plies=len(prefix),ply=ply,prefix=moves[:ply],fen=b.fen(),feature_orbit=k.hex(),own_root_cp=rec["cp"],earlier_prefix_protected_count=early_hits))
     if ply==min(20,len(moves)):break
     assert b.outcome(claim_draw=False)is None;b.push(b.parse_uci(moves[ply]))
    if options:
     options.sort(key=lambda x:rank(str(gid)+":"+str(x["ply"])))
     candidates.append(options[0]);stats["source_games_with_candidate"]+=1
 stats["eligible_final_gid_count"]=len(eligible);stats["considered_gid_count"]=len(consider)
 seen=set();out=[]
 for r in sorted(candidates,key=lambda x:rank(x["gid"])):
  if r["feature_orbit"]in seen:stats["duplicate_root"]+=1;continue
  seen.add(r["feature_orbit"]);out.append(r)
  if len(out)==a.target:break
 assert len(out)>=1024,("insufficient ordinary pool",len(out),dict(stats))
 a.out.mkdir(parents=True,exist_ok=False);fp=a.out/"pool.jsonl";fp.write_text("".join(json.dumps(x,sort_keys=True,separators=(",",":"))+"\n"for x in out))
 # Independent exact reread: all roots legal, ordinary and final known-path clear.
 for r in out:
  b=chess.Board()
  for i,u in enumerate(r["prefix"],1):
   b.push(b.parse_uci(u))
   if i>=12:assert not hit(union,orbit(b))
  assert b.fen()==r["fen"] and orbit(b).hex()==r["feature_orbit"] and sanity(b) and 12<=len(r["prefix"])<=20 and r["gid"]in eligible
 result=dict(status="OWN_G3_MID_PREFIX_POOL_QUARANTINE_ONLY_NO_TRAINING",v2_receipt_sha=a.v2_receipt_sha,known_digest_sha=a.union_sha,supplement_proof_sha=proofsha,rows_within_final_known_scope=eligible_row_count,hold_gid_sources=hold_pins,pool_sha=sha(fp),pool_count=len(out),source_gid_count=len({r["gid"]for r in out}),root_orbits=len(seen),ply_distribution=dict(collections.Counter(r["ply"]for r in out)),source_budget_distribution=dict(collections.Counter(r["source_budget"]for r in out)),early_prefix_overlap_count=sum(r["earlier_prefix_protected_count"]for r in out),stats=dict(stats),raw_source_bindings=sources,wall_seconds=time.monotonic()-t,limitations="Balanced own G3 searched 12–20 ply starts; ordinary proxy (material, developed center/minor, home/castled kings, intact queens, own root |CP|≤200), not opening quality proof. Prefix plies never labeled, unavoidable early common/test paths documented; all roots and intervening ply>=12 known-protected path-free. Source games have final eligible V2 rows and are not held. Own G3 teacher/label method unchanged; no training.")
 (a.out/"receipt.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n");print(json.dumps({k:v for k,v in result.items()if k!="raw_source_bindings"},sort_keys=True),flush=True)
if __name__=="__main__":main()
