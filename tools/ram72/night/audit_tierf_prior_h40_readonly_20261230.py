"""Read-only final known-scope joins of immutable V1/V2 and matched H40. No file writes."""
import pathlib,sys,hashlib,json,numpy as np,collections,time,struct,os,resource
B=pathlib.Path("blackthink-audit/ram72/night").resolve()
sys.path[:0]=[str(B),str(B/"claimsafe-v2")]
import final_mid_m10_m20_quarantine_delivery as A
t=time.monotonic()
def need(x,m): 
 if not x:raise RuntimeError(m)
def sha(p):return A.sha(p)
def verify(p,s):need(sha(p)==s,"SHA mismatch "+str(p));return p
def js(p):return json.loads(p.read_bytes())
def hx(b):return hashlib.sha256(b).hexdigest()
def u(path,s,count):
 a=A.sorted_dig(verify(path,s));need(len(a)==count,"u64 count");return a
def mem(a,x):return A.membership(a,x)
need(sha(B/"final_mid_m10_m20_quarantine_delivery.py")=="712ec6d3601e4a25dcfe04f6a336756efd2cb6ca17533edaac9a0bd07cbcc0cf","helper")
base=u(B/"g4-known-union-post-generated-smoke-20261230/known-all-digests.u64","0c9a906f11b848dadba2169a87936e8e96871dfec1f58071561cdbf532aa7720",28848045)
D=u(B/"opus-tierDE-20261230/tierD-positions.u64","00e4bc2548cfa7eb7c34a159f8a04357ff39332875fced054980c3ec63319665",4412156)
F=u(B/"opus-tierF-20261230/tierF-positions.u64","0b266bb646c146f3c1666c757dc8fe7c4ab865183a01b92307a29e98f0cf2c29",2204623)
fm=js(verify(B/"opus-tierF-20261230/manifest-F.json","aac2d5e134f66ad6d5aa1152228a7ba0c94661f423e931c1b9db179a2b19887c"))
src=fm["sources"];need(fm["tier"]=="F" and fm["digests"]==len(F) and fm["sha256"]==sha(B/"opus-tierF-20261230/tierF-positions.u64") and len(src)==22 and len({z["source"]for z in src})==22,"tierF manifest")
need(all(type(z["games"])is int and z["games"]>0 and z["unreadable"]==0 and z["canonical"]>=z["games"]for z in src),"source declarations")
need(sum(z["games"]for z in src)==17997 and sum(z["canonical"]for z in src)==2231085,"source counts")
def hexkeys(p,s,n):
 verify(p,s);xs=[]
 for l in p.open():
  b=bytes.fromhex(l.strip());need(len(b)==25,"exact key width");xs.append(A.dig(b))
 need(len(xs)==n,"exact source count");a=np.unique(np.array(xs,dtype="<u8"));need(len(a)==n,"digest collision or duplicate");return a
R=hexkeys(B.parent/"endgame/pawn-king-tempo-rfp-20261230/root-depth-and-pawn-source-eval-only-orbits.hex","3e1babae9537b45e7109933c20a594386a642afb10c12c8a01fee4a4b7b48d67",44487)
H=hexkeys(B/"g4-h40-warm-replay-20261230/audit/combined-depth-and-warm-eval-only-orbits.hex","56d0265687e8ac771288b3072bc4f21eac3d973f17a0ac69d0a02c168312a61f",47299)
L=hexkeys(B.parent/"calibration/failure-screen-20261230/main-evasion-lmp-next/all-eval-only.hex","04660d172e8e5d51b18dd531253350e306fc314d0291315ae8747851bdc7967a",4739)
M=hexkeys(B/"g4-mid200-sealed-eval-only-20261230/eval-only-full-paths.hex","c57ccfd20735f8691de349ab896876b4585663159188a689c8b543cd42857c3a",30739)
rdelta=u(B/"g4-h40-pawn-supplemental-20261230/new-delta.u64","633fc8696e3eb8a1589189bdb9cdc86836133d74a8f57c7b25c2366b183dfc55",90496)
ldelta=u(B/"g4-lmp-supplemental-20261230/lmp-delta.u64","f7bab8c044f0db2ef9ec19fb9e627599788d737fa2cf1005efb9b8a8a70db596",2965)
rh=np.union1d(R,H);need(np.array_equal(rh[~mem(base,rh)],rdelta),"root/H40 delta equivalence")
need(np.array_equal(L[~(mem(base,L)|mem(rdelta,L))],ldelta),"LMP delta equivalence")
pre=np.union1d(rdelta,ldelta);need(len(pre)==93461,"pre-M200 delta disjoint")
mnew=M[~(mem(base,M)|mem(pre,M))]
newpre=np.union1d(pre,mnew)
fbase=fD=fpre=fnew=0
for i in range(0,len(F),200000):
 f=F[i:i+200000];b=mem(base,f);d=mem(D,f);p=mem(pre,f);m=mem(mnew,f)
 fbase+=int(b.sum());fD+=int(d.sum());fpre+=int((b|p).sum());fnew+=int((b|p|m).sum())
need(len(F)-fD==fm["new_against_D"]==1432460,"manifest against D")
gi=B/"g4-final-hold-gid-inventory-20261230-derived"
gr=js(verify(gi/"combined-pre-tier-f-gids-receipt.json","520124a16fdff1535fefe025eeac8b6c08bd528e6f0bbf8d4c1ebf9287492f40"))
gi_path=verify(gi/"combined-pre-tier-f-gids.txt","143733edd358e21770dbf07e763cf9d228071f02120b99da120d68978024139f")
gg=list(map(int,gi_path.read_text().splitlines()));need(len(gg)==3782 and gg==sorted(set(gg)) and gr["combined_gid_count"]==3782 and gr["combined_gid_sha"]==sha(gi_path) and gr["source_count"]==len(gr["sources"])==16,"held list")
allg=set();oldg=set();newg=set()
for v in gr["sources"]:
 p,s=v.rsplit("::",1);z=list(map(int,verify(pathlib.Path(p),s).read_text().splitlines()));need(len(z)==len(set(z)) and all(0<=g<2**32 for g in z),"held source unique")
 allg.update(z)
 if pathlib.Path(p).parent.name=="g4-mid200-sealed-eval-only-20261230":newg.update(z)
 else:oldg.update(z)
need(set(gg)==allg and len(oldg)==3382 and len(newg)==400 and not oldg&newg,"held source union")
oldg=np.array(sorted(oldg),dtype="<u4");newg=np.array(sorted(newg),dtype="<u4")
audit=dict(status="TIERF_DECLARATION_AND_EXACT_DIGEST_MEMBERSHIP_VERIFIED_RAW_PGNS_NOT_AVAILABLE",tierF_count=len(F),tierF_sources=len(src),declared_games=sum(z["games"]for z in src),declared_source_canonical_sum=sum(z["canonical"]for z in src),source_sum_minus_unique=len(F)*0+sum(z["canonical"]for z in src)-len(F),against_D_overlap=fD,new_against_D=len(F)-fD,against_base_overlap=fbase,new_against_base=len(F)-fbase,against_pre_M200_overlap=fpre,new_against_pre_M200=len(F)-fpre,against_pre_F_overlap=fnew,new_against_pre_F=len(F)-fnew,post_base_pre_M200_delta=len(pre),M200_exact=len(M),M200_additive=len(mnew),pre_F_union_count=len(base)+len(newpre),preliminary_all_union_count=len(base)+len(newpre)+len(F)-fnew,old_gid_count=len(oldg),M200_gid_count=len(newg),whole_gid_count=len(gg),source_declarations=src)
print("TIERF "+json.dumps(audit,sort_keys=True),flush=True)
# per-row independent canonicalization from packed bytes; 64K chunks, no big dataset copies.
BITS={1:"base",2:"root_pawn",4:"h40_depth_warm",8:"LMP",16:"M200_path",32:"prior_whole_gid",64:"M200_whole_gid",128:"TierF"}
OLD_BASE=1+2+4+8+32
PRE_F=OLD_BASE+16+64
def count_masks(d,gid):
 m=np.zeros(len(d),dtype=np.uint8)
 for bit,a in [(1,base),(2,R),(4,H),(8,L),(16,M),(128,F)]:m|=mem(a,d).astype(np.uint8)*bit
 m|=np.isin(gid,oldg).astype(np.uint8)*32;m|=np.isin(gid,newg).astype(np.uint8)*64
 return m
def derive(rows):
 ct=collections.Counter()
 for i in range(0,len(rows),50000):
  q=rows[i:i+50000];k=A.canon_independent(q);d=np.fromiter((A.dig(x.tobytes())for x in k),dtype="<u8",count=len(k));gid=A.gidraw(q)
  masks=count_masks(d,gid);ct.update({int(j):int(n) for j,n in zip(*np.unique(masks,return_counts=True))})
 return ct
def stat(c):
 n=sum(c.values());preold=sum(v for k,v in c.items()if k&OLD_BASE==0);pref=sum(v for k,v in c.items()if k&PRE_F==0)
 return dict(rows=n,retained_pre_M200_TierF=preold,removed_pre_M200_TierF=n-preold,retained_pre_F=pref,additional_M200_removed=preold-pref,retained_final_scope=c[0],additional_F_removed=pref-c[0],total_removed=n-c[0],exclusive_masks=dict(sorted(c.items())),inclusive={v:sum(n for k,n in c.items()if k&b)for b,v in BITS.items()})
res=[];groups=collections.defaultdict(collections.Counter)
for version,pin,rowsn in [(1,"d062ea6263fdd777e332a37193b43926971d5286cefbb7190c3b4f4269145398",3667417),(2,"1941b5a763f9d1544f67a6e231a65852562fe314fe83f411b29c81d907f9b6ef",879119)]:
 root=B/f"g4-v{version}-private-draft-delivery-20261230";mn=root/f"ram-g4-v{version}-delivery-manifest-20261230.json";r=js(verify(mn,pin))
 total=collections.Counter()
 for name,x in sorted(r["files"].items()):
  if not name.endswith(".btd"):continue
  p=verify(root/name,x["sha256"]);need(p.stat().st_size==x["bytes"]==x["rows"]*32,"snapshot BTD width")
  ro,bu,ph=A.meta_name(name);d=np.memmap(p,mode="r",dtype=np.uint8).reshape(-1,32)
  c=derive(d);need(sum(c.values())==x["rows"],"snapshot count")
  cell=dict(version=f"V{version}",format="BTD32",file=name,sha=x["sha256"],role=ro,budget=bu,phase=ph,**stat(c))
  res.append(cell);total.update(c);groups[(ro,bu,ph)].update(c)
  print("CELL "+json.dumps(cell,sort_keys=True),flush=True)
 need(sum(total.values())==rowsn,"snapshot total")
 groups[(f"V{version}",)].update(total)
need(sum(groups[("V1",)].values())+sum(groups[("V2",)].values())==4546536,"prior combined total")
# Paired relabel data: original and new bytes can differ only signed CP, provenance
# sidecar binds exact source IDs / rows / GID / ply. Preserve both arms in same masks.
root=B/"g4-h40-own/final-matched-ab-quarantine"
hr=js(verify(root/"receipt.json","8b0e7e94fce160adef5e33d2fc14a552d3e4599e0cbdee7c55f3be02bbdcab92"))
old=js(verify(root/"OLD/manifest.json","6ca995f3bbdd896f2374961f7654696f9eaf0d7d78322e63a37b580bd3678ce2"));new=js(verify(root/"H40/manifest.json","5272aa6acd5e79c54e2fd79b8b71cf12319907737fcb34ef5480a0285710abd6"))
prf=js(verify(root/"independent-proof.json","62e3147353395902194f216dcb883334e8793ba175a9745bf0301dfb216720d8"));need(prf["matched_rows"]==72920 and old["rows"]==new["rows"]=={"train":72920,"validation":0},"pair scope")
need(old["source_receipt_sha"]==new["source_receipt_sha"]==sha(root/"receipt.json"),"H40 receipt link")
side=verify(root/"retained-replacement-source-ids.jsonl",hr["retained_ids_sha"])
ss=[json.loads(l)for l in side.open()];by={(x["segment"],x["batch"],x["source_id"],x["source_index"]):x for x in ss};need(len(by)==len(ss)==72920,"pair id sidecar")
seen=set();keys=set();allpair=collections.Counter();pairgroups=collections.defaultdict(collections.Counter);cpchanged=0
PP=struct.Struct("<HIIH")
need(len(old["files"])==len(new["files"])==60,"pair file count")
for o,n in zip(old["files"],new["files"]):
 name=n["file"];need(all(o[z]==n[z]for z in ["file","rows","role","source_budget","split","batch","segment"])and o["paired_h40_sha"]==n["sha256"],"pair meta")
 op=verify(root/"OLD"/name,o["sha256"]);np_=verify(root/"H40"/name,n["sha256"]);pp=verify(root/"H40"/(name+".provenance.bin"),n["provenance_sha"])
 aa=A.rows(op);bb=A.rows(np_);pv=pp.read_bytes()
 need(len(aa)==len(bb)==n["rows"] and len(pv)==PP.size*len(aa) and np.array_equal(aa[:,:24],bb[:,:24])and np.array_equal(aa[:,26:],bb[:,26:]),"pair non-CP bytes")
 ko=A.canon_independent(aa);kn=A.canon_independent(bb);need(np.array_equal(ko,kn),"pair canonical identity");gid=A.gidraw(aa);d=np.fromiter((A.dig(x.tobytes())for x in ko),dtype="<u8",count=len(ko));m=count_masks(d,gid)
 for j,(sid,idx,gg,ply) in enumerate(PP.iter_unpack(pv)):
  id_=(n["segment"],n["batch"],sid,idx);x=by[id_];k=ko[j].tobytes();need(id_ not in seen and k not in keys and x["key"]==k.hex() and gg==gid[j]==x["gid"]and x["ply"]==ply and x["role"]==n["role"]and x["budget"]==n["source_budget"],"pair sidecar exact")
  need(int.from_bytes(aa[j,24:26].tobytes(),"little",signed=True)==x["old_cp"] and int.from_bytes(bb[j,24:26].tobytes(),"little",signed=True)==x["new_cp"] and int(aa[j,26])==x["wdl"] and int(aa[j,27])==x["stm"],"pair cp/wdl/stm")
  cpchanged+=x["old_cp"]!=x["new_cp"];seen.add(id_);keys.add(k)
 c=collections.Counter({int(j):int(n)for j,n in zip(*np.unique(m,return_counts=True))})
 allpair.update(c);pairgroups[(n["role"],n["source_budget"],n["split"],"mid")].update(c)
 res.append(dict(version="H40_OLD_MATCHED",format="BTD32+PROV12",file=name,old_sha=o["sha256"],h40_sha=n["sha256"],provenance_sha=n["provenance_sha"],role=n["role"],budget=n["source_budget"],split=n["split"],phase="mid",**stat(c)))
need(len(seen)==len(keys)==sum(allpair.values())==72920 and seen==set(by) and cpchanged==69992,"pair full count")
need(verify(root/"retained-feature-orbits.bin",hr["retained_keys_sha"]).read_bytes()==b"".join(sorted(keys)),"pair canonical inventory")
print("H40 "+json.dumps(dict(**stat(allpair),cp_changed=cpchanged,paired_non_cp_mismatch=0,groups={str(k):stat(v)for k,v in pairgroups.items()}),sort_keys=True),flush=True)
allprior=groups[("V1",)]+groups[("V2",)]
summary=dict(status="READ_ONLY_KNOWN_SCOPE_SNAPSHOT_CROSSJOIN_NO_TRAINING",tierF=audit,mask_legend=BITS,prior_combined=stat(allprior),prior_groups={str(k):stat(v)for k,v in groups.items()},H40_matched_each_arm=stat(allpair),H40_groups={str(k):stat(v)for k,v in pairgroups.items()},reported_prior_baseline=4540867,baseline_pre_M200_exact_match=stat(allprior)["retained_pre_M200_TierF"]==4540867,baseline_pre_F_exact_match=stat(allprior)["retained_pre_F"]==4540867,source_files=res,wall_seconds=time.monotonic()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,limitations=["Actual raw TierF PGN source histories unavailable; manifest source-level counts are declarations, exact union and relative overlap measured.","Hash membership of known canonical feature identities, not unknown historical completeness. V1/V2 immutable row game IDs only; no new full-history replay or source-prefix metadata introduced.","Phase/role inherited from independently verified pinned snapshot manifests, no row reclassification. H40 paired rows held symmetrically, no relabel/training.","No output dataset, no new combined union file. Prospective counts only; final root inventory may expand after later smoke/diagnoses."])
print("SUMMARY "+json.dumps(summary,sort_keys=True),flush=True)

