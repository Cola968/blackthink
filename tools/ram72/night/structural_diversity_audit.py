"""Bounded pre-release structural metadata audit ONLY.
No source/label export, search, training, PGN replay, or selection manifest written.
Four frozen chronological wave quartiles, four train BTD budget/phase cells each.
Matched candidate rows have same GID/coarse label controls. BTD lacks full history;
results are coverage proxies, never data eligibility or improvement claims.
"""
import argparse,collections,hashlib,json,math,pathlib,re,statistics,time
import chess,numpy as np
from verify_night_selfplay import REC,board_from_key,orbit,packed,sha,require
RECEIPT_SHA="c899e59ce7be453e65eaa686c0344a76eb21076feda60b38a37f4e8750b55329"
SEED=370020261230;CAP=128;CHOSEN_PER_GAME=4
def stable(*x):return int.from_bytes(hashlib.sha256("|".join(map(str,x)).encode()).digest()[:8],"big")
def check(p,h):require(sha(p)==h,"pin mismatch "+str(p))
def pinned(xs):
 r=[]
 for x in xs:
  h,n=x.split(":",1);p=pathlib.Path(n).resolve();check(p,h);r.append((h,p))
 return r
def cband(cp):
 return sum(cp>=v for v in (-300,-100,-30,30,100,300))
def structural(b):
 # Color and horizontal canonical, no cp, outcome, threat gap, or evaluation.
 if not b.turn:b=b.mirror()
 h=b.transform(chess.flip_horizontal)
 if packed(h)<packed(b):b=h
 mats=[];pawns=[];ranks=[];kings=[];contacts=[]
 for c in (True,False):
  pc=[len(b.pieces(t,c)) for t in (1,2,3,4,5)]
  mats.append((pc[0]//2,min(3,pc[1]+pc[2]),min(2,pc[3]),min(1,pc[4])))
  ps=list(b.pieces(chess.PAWN,c));fs={chess.square_file(q) for q in ps}
  islands=sum(f-1 not in fs for f in fs);doubles=len(ps)-len(fs)
  pair=sum(f+1 in fs for f in fs)
  pawns.append((min(3,islands),min(2,doubles),min(3,pair)))
  ranks.append(tuple(min(3,sum((chess.square_rank(q) if c else 7-chess.square_rank(q))//2==i for q in ps)) for i in range(4)))
  kings.append(chess.square_file(b.king(c))//2)
  contacts.append(min(3,sum(bool(b.attacks(q)&b.occupied_co[not c]) for q in ps)))
 # Four coarse levels. Level 0 intentionally records fine joint sparsity.
 # Skip to coarser bins until >=20 distinct frequency-fit source games.
 return (tuple(mats+pawns+ranks+kings+contacts),
         tuple(mats+pawns+kings),
         tuple(mats+pawns),
         tuple(mats),("fallback",))
def sigmetrics(xs):
 n=len(xs);c=collections.Counter(xs)
 H=-sum((v/n)*math.log(v/n) for v in c.values()) if n else 0
 return dict(n=n,distinct=len(c),effective_entropy=math.exp(H) if n else 0,simpson_effective=1/sum((v/n)**2 for v in c.values()) if n else 0,repeated_fraction=1-len(c)/n if n else None)
def main(a):
 start=time.monotonic();recp=pathlib.Path(a.receipt).resolve();check(recp,RECEIPT_SHA);rec=json.loads(recp.read_text())
 require(rec["status"]=="PARTIAL_KNOWN_SCOPE_DERIVATIVE_QUARANTINE_ONLY_NO_TRAINING" and rec["kept"]==2618770,"wrong original v6 derivative")
 root=recp.parent;ds=pinned(a.digest);require(len(ds)>=2,"current known + UHO digests required")
 arr=[]
 for h,p in ds:
  require(p.stat().st_size>0 and p.stat().st_size%8==0,"bad digest")
  z=np.memmap(p,dtype="<u8",mode="r");require(np.all(z[1:]>z[:-1]),"unsorted digests");arr.append(z)
 exact=pinned(a.exclude);idspec=pinned(a.exclude_ids)
 exclude=set();ids=set()
 for h,p in exact:
  for l in p.open():
   k=bytes.fromhex(l.strip());require(len(k)==25,"bad exact orbit");exclude.add(k)
 for h,p in idspec:
  ids.update(int(l.strip()) for l in p.open() if l.strip())
 def blocked(b):
  k=orbit(b)
  if k in exclude:return True
  x=np.uint64(int.from_bytes(hashlib.sha256(k).digest()[:8],"little"))
  for d in arr:
   j=int(np.searchsorted(d,x))
   if j<len(d) and d[j]==x:return True
  return False
 files=collections.defaultdict(dict)
 for x in rec["files"]:
  m=re.fullmatch(r"runs/wave-(\d+)/verified/QUARANTINE-train-n(10000|20000)-(mid|end)\.btd",x["path"])
  if m:files[int(m[1])][(int(m[2]),m[3])]=x
 cells=((10000,"mid"),(10000,"end"),(20000,"mid"),(20000,"end"))
 waves=sorted(w for w,x in files.items() if set(x)==set(cells));require(len(waves)>=4,"wave inventory")
 chosen=[min(waves[i*len(waves)//4:(i+1)*len(waves)//4],key=lambda w:stable(SEED,"wave",w)) for i in range(4)]
 used=set(ids);groups=[];audit=[];reasons=collections.Counter()
 for w in chosen:
  for depth,phase in cells:
   if time.monotonic()-start>a.wall:raise TimeoutError("metadata cap")
   meta=files[w][depth,phase];p=root/meta["path"];check(p,meta["sha256"]);require(p.stat().st_size==meta["retained"]*REC.size,"BTD size")
   # Sample based on stable GID hash, then per GID one shared parent category.
   by=collections.defaultdict(lambda:collections.defaultdict(list))
   for occ,piece,cp,wdl,stm,gid in REC.iter_unpack(p.read_bytes()):
    if gid in used:continue
    k=occ.to_bytes(8,"little")+piece+bytes([stm])
    c=(cband(cp),wdl,stm)
    z=(stable(SEED,gid,k.hex()),k)
    v=by[gid][c]
    # At most four deterministic candidates per matched parent subgroup.
    if len(v)<CHOSEN_PER_GAME:v.append(z)
    else:
     m=max(range(len(v)),key=lambda i:v[i][0])
     if z[0]<v[m][0]:v[m]=z
   count=0;reject=collections.Counter()
   for gid,classes in sorted(by.items(),key=lambda z:stable(SEED,w,depth,phase,z[0])):
    opts=[(c,v) for c,v in classes.items() if len(v)>=2]
    if not opts:reject["only_one_parent_match"]+=1;continue
    c,v=min(opts,key=lambda z:stable(SEED,gid,z[0]))
    sigs=[]
    for _,k in sorted(v):
     b=board_from_key(k)
     if blocked(b):reject["known_protected_candidate"]+=1;continue
     sigs.append(structural(b))
    if len(sigs)<2:reject["protected_or_sparse"]+=1;continue
    # Assign frequency-fit vs comparison by independent GID hash.
    split="fit" if stable(SEED,"fit",gid)%2 else "comparison"
    groups.append(dict(gid=gid,cell=(depth,phase),parent=(depth,phase,*c),split=split,candidates=sigs))
    used.add(gid);count+=1
    if count==CAP:break
   reasons.update(reject)
   audit.append(dict(wave=w,depth=depth,phase=phase,file_sha=meta["sha256"],retained_rows=meta["retained"],observed_groups=len(by),sampled_groups=count,reject=dict(reject)))
 require(len({g["gid"] for g in groups})==len(groups),"GID duplicate")
 # Game-level support derived only from fit half, not comparison.
 fit=collections.defaultdict(collections.Counter)
 for g in groups:
  if g["split"]=="fit":
   for i in range(5):
    for k in {v[i] for v in g["candidates"]}:fit[g["cell"],i][k]+=1
 def category(cell,s):
  for i,k in enumerate(s):
   count=fit[cell,i][k]
   if count>=20:
    freq=[v for v in fit[cell,i].values() if v>=20]
    weight=max(.5,min(4.,math.sqrt(statistics.median(freq)/count)))
    return (i,k,count,weight)
  return (4,("unsupported",),0,1.0)
 hist=collections.defaultdict(collections.Counter);aa=[];bb=[];a_back=[];b_back=[];marginal=collections.Counter();changed=0
 full_by={}
 for g in groups:
  if g["split"]!="comparison":continue
  gid=g["gid"];cell=g["cell"];cs=g["candidates"]
  z=[category(cell,s) for s in cs]
  aidx=stable(SEED,"uniform",gid)%len(cs)
  bidx=aidx
  if stable(SEED,"weighted_half",gid)%2==1:
   bidx=min(range(len(cs)),key=lambda i:-math.log((stable(SEED,"lottery",gid,i)+1)/(2**64+1))/z[i][3])
  changed+=aidx!=bidx
  aa.append((cell,cs[aidx][0]));bb.append((cell,cs[bidx][0]))
  a_back.append((cell,z[aidx][0],z[aidx][1]));b_back.append((cell,z[bidx][0],z[bidx][1]))
  marginal[str(g["parent"])]+=1
  for arm,i in (("A",aidx),("B",bidx)):
   hist[arm]["backoff_"+str(z[i][0])]+=1
   hist[arm]["unsupported"]+=z[i][2]==0
   hist[arm]["rare_support_20_39"]+=20<=z[i][2]<40
  full_by.setdefault(str(cell),{"A":[],"B":[]})
  full_by[str(cell)]["A"].append(cs[aidx][0]);full_by[str(cell)]["B"].append(cs[bidx][0])
 A=sigmetrics(aa);B=sigmetrics(bb);D=sigmetrics(a_back);E=sigmetrics(b_back)
 gain=(B["simpson_effective"]/A["simpson_effective"]-1) if A["n"] else None
 rr=(A["repeated_fraction"]-B["repeated_fraction"])/A["repeated_fraction"] if A["n"] and A["repeated_fraction"] else None
 result=dict(scope="READ_ONLY_KNOWN_PARTIAL_SCOPE_METADATA_NOT_RELEASED",receipt_sha=RECEIPT_SHA,seed=SEED,waves=chosen,cells=audit,fit_games=sum(g["split"]=="fit" for g in groups),comparison_games=len(aa),one_position_per_game=True,game_ess_each=len(aa),rows_changed=changed,full_joint_A=A,full_joint_B=B,supported_backoff_A=D,supported_backoff_B=E,full_joint_simpson_gain=gain,relative_repeated_signature_reduction=rr,arm_support={k:dict(v) for k,v in hist.items()},per_cell_coverage={k:{i:sigmetrics(v) for i,v in z.items()} for k,z in full_by.items()},parent_marginal_same_each_arm=dict(marginal),reject=dict(reasons),digest_pins=[[h,str(p)] for h,p in ds],exact_pins=[[h,str(p)] for h,p in exact],game_exclusion_pins=[[h,str(p)] for h,p in idspec],wall=time.monotonic()-start,limitations="small wave-stratified proxy, one GID per group; BTD no full legal history or ply, no temporal spacing proof. This does not certify training eligibility, challenge difficulty or Elo; no rows emitted; actual packs require later full path and holdout gates.")
 result["feasibility_gate"]=bool(gain is not None and rr is not None and gain>=.20 and rr>=.10 and len(aa)>=512 and all(x["sampled_groups"]>=64 for x in audit))
 require(time.monotonic()-start<=a.wall,"metadata wall cap")
 print(json.dumps(result,sort_keys=True))
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--receipt",required=True);p.add_argument("--digest",action="append",required=True);p.add_argument("--exclude",action="append",required=True);p.add_argument("--exclude-ids",action="append",required=True);p.add_argument("--wall",type=float,default=120);main(p.parse_args())
