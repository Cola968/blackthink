import numpy as np, pathlib, hashlib, sys, chess
from verify_night_selfplay import orbit, board_from_key, packed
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
def canon_independent(raw):
 occ=raw[:,:8]; packed_n=raw[:,8:24]; side=raw[:,27]
 mask=np.unpackbits(occ,axis=1,bitorder="little").astype(bool);n=mask.sum(axis=1)
 pieces=np.empty((len(raw),32),dtype=np.uint8);pieces[:,::2]=packed_n&15;pieces[:,1::2]=packed_n>>4
 valid=J<n[:,None]
 assert np.all(side<=1) and np.all(pieces[valid]<12) and np.all(pieces[~valid]==0)
 expanded=np.full((len(raw),64),255,dtype=np.uint8);expanded[mask]=pieces[valid]
 grid=expanded.reshape(-1,8,8)
 out=np.concatenate([occ,packed_n,side[:,None]],axis=1)
 for z,swap in [(grid[:,:,::-1],False),(grid[:,::-1,:],True),(grid[:,::-1,::-1],True)]:
  flat=z.reshape(-1,64); ispiece=flat!=255
  compact=np.zeros((len(raw),32),dtype=np.uint8)
  p=flat[ispiece]
  if swap:p=np.where(p<6,p+6,p-6).astype(np.uint8)
  compact[valid]=p
  v=np.concatenate([np.packbits(ispiece,axis=1,bitorder="little"),compact[:,::2]+(compact[:,1::2]<<4),(side^int(swap))[:,None]],axis=1)
  diff=v!=out;first=np.argmax(diff,axis=1)
  less=np.any(diff,axis=1)&(v[np.arange(len(v)),first]<out[np.arange(len(v)),first])
  out[less]=v[less]
 return out

import argparse,collections,json,re,time
BASE=pathlib.Path("blackthink-audit/ram72/night")
V1=BASE/"claimsafe-v1-cleaned-terminal-20261230"
SIDE=BASE/"claimsafe-v1-post-see-timed-holdout-20261230"
GID=BASE.parent/"endgame/see-timed-frozen-20261230/eval-only-source-game-ids.txt"
MF=GID.with_name("manifest.json")
PINS={V1/"receipt.json":"a9ac2d619df00706b78bea097e110cc2ac27eeb8d15452460224bf20d9ce6628",SIDE/"receipt.json":"d74055f66a1461757ee8df1c080841fecc653aa82b65cca209be9ae7c292b771",SIDE/"v1-removals.jsonl":"a3b9f1a5124d6ddd8c4267b5703cfa98a37d9b8170ce675ea492e54f0b08ba36",GID:"355b8f6c7770524956f6f6fbd341cbaae81ee3361d8526a68459c014f9f83844",MF:"e5699f170829d1e32923945f79019b50272542e7d0b96bcdc9c77cf172701cf4"}
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for b in iter(lambda:f.read(1<<20),b""):h.update(b)
 return h.hexdigest()
def js(p):return json.loads(p.read_text())
def gids(p):
 x=[int(v) for v in p.read_text().splitlines()];assert all(0<=v<2**32 for v in x) and len(x)==len(set(x));return set(x)
def digest(keys):
 return np.fromiter((int.from_bytes(hashlib.sha256(k).digest()[:8],"little") for k in keys),dtype="<u8",count=len(keys))
def search_sorted(arr,values):
 if not len(arr):return np.zeros(len(values),dtype=bool)
 i=np.searchsorted(arr,values);return (i<len(arr))&(arr[np.minimum(i,len(arr)-1)]==values)
def gid_array(x):
 return np.ascontiguousarray(x[:,28:32]).view("<u4").ravel()
def rows_by_file(p):
 return np.frombuffer(p.read_bytes(),dtype=np.uint8).reshape(-1,32)
def unpack_arg(s):
 p,h=s.rsplit(":",1);p=pathlib.Path(p);assert sha(p)==h
 return p,h
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--out",required=True,type=pathlib.Path)
 ap.add_argument("--known-digests",required=True,help="path:sha256 sorted uint64 LE SHA256 prefix")
 ap.add_argument("--additional-hold-gids",action="append",default=[],help="path:sha256; exact numeric V1 game IDs only, no guesses")
 ap.add_argument("--v2-n10000-keys",help="path:sha256 sorted exact 25-byte orbits (retained V2)")
 ap.add_argument("--v2-n20000-keys",help="path:sha256 sorted exact 25-byte orbits (retained V2)")
 a=ap.parse_args();start=time.monotonic();assert not a.out.exists()
 for p,h in PINS.items():assert sha(p)==h,(p,h)
 pre=js(V1/"receipt.json");side=js(SIDE/"receipt.json")
 assert pre["kept"]==3703009 and side["source_v1_rows"]==3703009 and side["v1_kept_after_sidecar"]==3693670
 tg=gids(GID);assert len(tg)==200 and tg=={int(x["game_id"]) for x in js(MF)["starts"]}
 own_hold=set(tg);inputs={str(p):h for p,h in PINS.items()}
 for arg in a.additional_hold_gids:
  p,h=unpack_arg(arg);inputs[str(p)]=h;own_hold.update(gids(p))
 hp,hh=unpack_arg(a.known_digests);inputs[str(hp)]=hh
 known=np.memmap(hp,dtype="<u8",mode="r");assert len(known) and np.all(known[1:]>known[:-1])
 both=bool(a.v2_n10000_keys and a.v2_n20000_keys);assert both or not(a.v2_n10000_keys or a.v2_n20000_keys)
 v2={}
 if both:
  for budget,arg in [(10000,a.v2_n10000_keys),(20000,a.v2_n20000_keys)]:
   p,h=unpack_arg(arg);inputs[str(p)]=h
   v2[budget]=np.fromfile(p,dtype="V25");assert p.stat().st_size==25*len(v2[budget]) and np.array_equal(np.unique(v2[budget]),v2[budget])
  assert not np.any(search_sorted(v2[10000],v2[20000])),"V2 keys not globally deduped"
 prior={r["path"]:r for r in pre["files"]};sr={r["file"]:r for r in side["files"]}
 assert prior.keys()==sr.keys() and len(prior)==612
 rm=collections.defaultdict(dict)
 for l in (SIDE/"v1-removals.jsonl").open():
  x=json.loads(l);assert x["file"] in prior and x["index"] not in rm[x["file"]]
  rm[x["file"]][x["index"]]=x
 assert sum(map(len,rm.values()))==9339
 a.out.mkdir(parents=True,exist_ok=False)
 rows_total=0;counts=collections.Counter();bycell=collections.defaultdict(collections.Counter);files=[];seen_keys=[];timed_gids=collections.Counter();cross=[]
 with (a.out/"new-removals.jsonl").open("x") as jr:
  for idx,(name,meta) in enumerate(sorted(prior.items())):
   assert not pathlib.Path(name).is_absolute() and ".." not in pathlib.Path(name).parts
   m=re.fullmatch(r"QUARANTINE-(train|val)-n(10000|20000)-(mid|end)\.btd",pathlib.Path(name).name);assert m,name
   cell=m.group(1)+"/"+m.group(2)+"/"+m.group(3);budget=int(m.group(2))
   src=V1/name;assert sha(src)==meta["sha256"]==sr[name]["source_sha256"]
   data=rows_by_file(src);assert len(data)==meta["retained"]==sr[name]["source_rows"]
   gids0=gid_array(data);keys=canon(data);keys_v=keys.view("V25").ravel();digs=digest(keys)
   # Bit masks are exclusive combinations: prior timed sidecar, all exact source GIDs,
   # canonical protected union digest hit, V2 duplicate preferred at equal-or-higher budget.
   reason=np.zeros(len(data),dtype=np.uint8)
   for i,x in rm[name].items():
    assert 0<=i<len(data) and int(gids0[i])==x["gid"] and hashlib.sha256(data[i]).hexdigest()==x["row_sha256"]
    assert x["mask"] in (1,2,3) and bool(x["mask"]&1)==(x["gid"] in tg)
    if x["mask"]&2:
     assert keys[i].tobytes().hex()==x["protected_orbit"]
     assert search_sorted(known,digs[i:i+1])[0],"Final union missing timed orbit"
    reason[i]|=1
   timed=np.isin(gids0,list(tg));assert np.all(reason[timed]&1),"Whole timed GID not held in sidecar"
   timed_gids.update(map(int,gids0[timed]))
   reason[np.isin(gids0,list(own_hold))]|=2
   reason[search_sorted(known,digs)]|=4
   if both:
    v10=search_sorted(v2[10000],keys_v);v20=search_sorted(v2[20000],keys_v)
    v_loss=v20|(v10 if budget==10000 else False)
    v_win=v10 if budget==20000 else np.zeros(len(data),dtype=bool)
    reason[v_loss]|=8
    for i in np.where((v_loss|v_win)&((reason&7)==0))[0]:
     cross.append(dict(key=keys[i].tobytes().hex(),file=name,index=int(i),gid=int(gids0[i]),v1_budget=budget,v2_budget=10000 if v10[i] else 20000,action="HOLD_V2_LOWER_BUDGET" if v_win[i] else "HOLD_V1"))
   for i in np.where(reason!=0)[0]:
    if not reason[i]&1 or reason[i]&8:
     jr.write(json.dumps(dict(file=name,index=int(i),gid=int(gids0[i]),key=keys[i].tobytes().hex(),mask=int(reason[i]),row_sha256=hashlib.sha256(data[i]).hexdigest()),sort_keys=True,separators=(",",":"))+"\n")
   keep=reason==0
   dst=a.out/"data"/name;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(data[keep].tobytes())
   seen_keys.append(keys_v[keep].copy());local=collections.Counter(map(int,reason));counts.update(local);bycell[cell].update(local)
   rows_total+=len(data);assert int((reason&1!=0).sum())==len(rm[name]) and len(data)-len(rm[name])==sr[name]["kept"]
   files.append(dict(path=name,source_rows=len(data),source_sha256=meta["sha256"],kept=int(keep.sum()),sha256=sha(dst),mask_counts=dict(local),cell=cell))
   if (idx+1)%100==0:print("filter",idx+1,rows_total,"elapsed",round(time.monotonic()-start,1),flush=True)
 assert rows_total==3703009 and sum(v for r,v in counts.items() if r&1)==9339 and len(timed_gids)==200 and sum(timed_gids.values())==9026
 # Independent direct re-read uses expanded board method, not first pass compact transform.
 retained_keys=np.concatenate(seen_keys);del seen_keys
 retained_sorted=np.sort(retained_keys);assert len(retained_sorted)==len(np.unique(retained_sorted)),"Unexpected duplicate within V1; audit before release"
 cross_v2_hold={bytes.fromhex(x["key"]) for x in cross if x["action"]=="HOLD_V2_LOWER_BUDGET"}
 recount=collections.Counter();allrescan=[]
 for item in files:
  p=a.out/"data"/item["path"];assert sha(p)==item["sha256"]
  data=rows_by_file(p);assert len(data)==item["kept"]
  if not len(data):continue
  key=canon_independent(data);assert not np.any(search_sorted(known,digest(key)))
  assert not np.any(np.isin(gid_array(data),list(own_hold)))
  xv=key.view("V25").ravel()
  if both:
   assert not np.any(search_sorted(v2[20000],xv))
   newover=search_sorted(v2[10000],xv)
   assert all(bytes(k) in cross_v2_hold for k in xv[newover])
  allrescan.append(xv.copy());recount[item["cell"]]+=len(data)
 assert np.array_equal(np.sort(np.concatenate(allrescan)),retained_sorted),"Independent orbit rescan mismatch"
 kp=a.out/"v1-retained-orbits.bin";kp.write_bytes(retained_sorted.tobytes())
 cq=a.out/"cross-v2-removals.jsonl";cq.write_text("".join(json.dumps(x,sort_keys=True,separators=(",",":"))+"\n" for x in cross))
 receipt=dict(status="KNOWN_SCOPE_V1_DERIVATIVE_QUARANTINE_ONLY_NO_TRAINING",source_original_rows=3864850,source_terminal_rows=3703009,prior_timed_sidecar_rows=9339,source_after_sidecar_rows=3693670,additional_after_sidecar_excluded=3693670-counts[0],retained=counts[0],exclusive_mask_counts=dict(counts),mask_legend={"1":"pinned prior timed sidecar","2":"whole held numeric GID","4":"final conservative known protected digest","8":"exact V2 duplicate preferred"},by_cell={k:{"source":sum(v.values()),"after_sidecar":sum(n for b,n in v.items() if not b&1),"retained":v[0],"rescan_retained":recount[k],"exclusive_masks":dict(v)} for k,v in sorted(bycell.items())},timed_gid_count=len(timed_gids),timed_gid_rows=sum(timed_gids.values()),all_held_gid_count=len(own_hold),known_digests_count=len(known),independent_rescan="PASS_ZERO_KNOWN_DIGEST_OR_HELD_GID_OVERLAP",within_v1_exact_duplicate_count=0,v2_cross_check=bool(both),cross_v2_hold_rows=len(cross_v2_hold),cross_v2_rules="Prefer 20k; same budget prefer V2 corrected generator. If lower-budget V2 overlaps keep V1 and require counterpart removal from V2 before handoff. No training release.",v2_cross_report_sha=sha(cq),retained_key_count=len(retained_sorted),retained_key_sha=sha(kp),new_removals_sha=sha(a.out/"new-removals.jsonl"),inputs=inputs,files=files,wall_seconds=time.monotonic()-start,limitations="Known-scope derivative only. Historical raw histories/holdouts and target checkpoint clearance are unresolved; no labels rewritten or data released. Packed feature symmetry omits castling/EP/history by design; conservative exclusion. Earlier V1 and sidecar sources immutable. V2 snapshot exact scope only; rejoin if source grows.")
 (a.out/"receipt.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
 print(json.dumps({k:v for k,v in receipt.items() if k not in ("inputs","files")},sort_keys=True),flush=True)
if __name__=="__main__":main()
