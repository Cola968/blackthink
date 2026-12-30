"""Materialize new immutable prospective claimsafe gate from a final augmented union.
No activation, controller launch, training or p0 change. Default copies artifacts under the existing handover root. Explicit V3 direct mode
binds a newly materialized immutable regular union already inside that root; all V2
source, membership, sample, authority, and independent gate_load checks remain.
"""
import argparse,copy,hashlib,json,pathlib,re,shutil,stat,sys,time
import numpy as np
D=pathlib.Path("blackthink-audit/ram72/night/claimsafe-v2").resolve();sys.path.insert(0,str(D))
from gate_v2 import gate_load
from verify_night_selfplay import sha
ENG="2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa"
NET="73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1"
CONT="2f4a21dd18a729db8c9f41f45a687f261c557ef68c8be01f4637b0ee23d71ec5"
DD="00e4bc2548cfa7eb7c34a159f8a04357ff39332875fced054980c3ec63319665"
EE="df30f4f0d78a787028fc41e13f67091006594ae15e3879dd6a72624feb79b75e"
DR="e6c5591664c25671a1433f4320698e716420e6b4761b3c4e0ef608aef06b7dab"
def readj(p):return json.loads(p.read_text())
def pins(arg):
 p,h=arg.rsplit("::",1);p=pathlib.Path(p).resolve();assert sha(p)==h,(p,h);return p,h
def sorted_u64(p):
 assert p.stat().st_size%8==0
 m=np.memmap(p,dtype="<u8",mode="r");assert len(m)>0
 for i in range(0,len(m)-1,1000000):
  a=m[i:min(i+1000001,len(m))];assert np.all(a[1:]>a[:-1]),p
 return m
def in_union(union,vals):
 for i in range(0,len(vals),1000000):
  z=vals[i:i+1000000];j=np.searchsorted(union,z);assert np.all(j<len(union)) and np.array_equal(union[j],z),"required union membership missing"
def path_keys(p):
 raw=p.read_text().splitlines();k={bytes.fromhex(v) for v in raw};assert len(raw)==len(k) and k and all(len(v)==25 for v in k)
 return k,np.unique(np.fromiter((int.from_bytes(hashlib.sha256(v).digest()[:8],"little") for v in k),dtype="<u8",count=len(k)))
def writej(p,value):
 with p.open("x") as f:json.dump(value,f,sort_keys=True,indent=2);f.write("\n")
def direct_stat(root,up,raw_path,old_d,expected):
 # A direct union is a new, regular, read-only single-link file in a nested
 # handover directory. No path alias/symlink, old gate or outside source.
 raw=pathlib.Path(raw_path).absolute()
 assert raw==up and up.is_relative_to(root) and up.parent!=root and up!=old_d,"direct union path/old gate"
 rel=up.relative_to(root)
 assert len(rel.parts)>=2 and up.name=="known-all-digests.u64","direct nested union name"
 cur=root
 for part in rel.parts:
  cur=cur/part;assert not cur.is_symlink(),"direct path symlink"
 st=up.lstat()
 assert stat.S_ISREG(st.st_mode) and stat.S_IMODE(st.st_mode)==0o444 and st.st_nlink==1 and st.st_dev==root.stat().st_dev,"direct union must be regular 0444 single-link same filesystem"
 assert sha(up)==expected,"direct union digest"
 return dict(relative_path=rel.as_posix(),device=st.st_dev,inode=st.st_ino,bytes=st.st_size,links=st.st_nlink,mode="0444",mtime_ns=st.st_mtime_ns,ctime_ns=st.st_ctime_ns)
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--root",required=True,type=pathlib.Path);ap.add_argument("--prior-gate",required=True);ap.add_argument("--union",required=True);ap.add_argument("--union-receipt",required=True)
 ap.add_argument("--v2-sample-receipt",required=True,help="path::sha256; exact sealed final V2 receipt")
 ap.add_argument("--required-digest",action="append",default=[],help="path::sha256 e.g. TierD, TierE, diagnosis roots, benchmark supplements")
 ap.add_argument("--required-key",action="append",default=[],help="path::sha256 exact canonical hex supplemental source")
 ap.add_argument("--supplement-proof",help="path::sha256 independent actual supplemented V2 proof");ap.add_argument("--direct-immutable-union",action="store_true",help="Explicitly bind new regular 0444 union already nested under handover root, no copy");ap.add_argument("--version",required=True);ap.add_argument("--owner-message",required=True,help="Actual latest owner's direct continuation authorization message ID; existing gate fields unchanged")
 a=ap.parse_args();t=time.monotonic();root=a.root.resolve();assert re.fullmatch(r"[a-z0-9-]+",a.version)
 assert a.owner_message.startswith("Sentinel_") and len(a.owner_message)>20
 prev,ph=pins(a.prior_gate);assert prev.parent==root
 old,checked=gate_load(prev,ph,"QUARANTINE_ONLY");assert old["engine"]["sha256"]==ENG and old["network"]["sha256"]==NET and old["sources"]["controller_v2.py"]==CONT
 old_base=checked("base_gate");base=readj(old_base);old_d=checked("known_all_digests")
 up,uh=pins(a.union);rp,rh=pins(a.union_receipt);rec=readj(rp)
 direct=None
 if a.direct_immutable_union:
  direct=direct_stat(root,up,a.union.rsplit("::",1)[0],old_d,uh)
 if rec["status"]=="KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING":
  assert rec["union_sha"]==uh
  rec_rows=rec["union_rows"];rec_limit=rec["residual_scope"]
  extra=[dict(path=n,sha256=v["sha256"],key_count=v["unique_exact_keys"])for n,v in rec.get("extra_orbit_sources",{}).items()]
 elif rec["status"]=="V2_SUPPLEMENTAL_KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING":
  assert rec["new_union_sha"]==uh and a.supplement_proof
  pp,pph=pins(a.supplement_proof);proof=readj(pp);assert proof["status"]=="INDEPENDENT_V2_SUPPLEMENTAL_VERIFIED_NO_TRAINING" and proof["new_union_sha"]==uh and proof["supplemental_receipt_sha"]==rh and proof["final_known_overlap"]==proof["final_sealed_overlap"]==0
  rec_rows=rec["new_union_digests"];rec_limit=rec["limitations"]
  extra=list(rec["source_key_counts"])
 else:raise ValueError("unrecognized augmented known union receipt")
 union=sorted_u64(up);assert rec_rows==len(union)
 # Old gate might be the newest protected continuation gate; prove its entire
 # digest population included even if union receipt's source_old_sha older.
 in_union(union,sorted_u64(old_d))
 deps={"prior_gate_known_digest":dict(path=str(old_d),sha256=sha(old_d),rows=old_d.stat().st_size//8)}
 seen=set()
 for arg in a.required_digest:
  p,h=pins(arg);vals=sorted_u64(p);in_union(union,vals);seen.add(h);deps[str(p)]=dict(sha256=h,rows=len(vals),format="uint64-le")
 assert {DD,EE,DR}<=seen,"missing required TierD/E/diagnosis roots"
 for arg in a.required_key:
  p,h=pins(arg);keys,vals=path_keys(p);in_union(union,vals);deps[str(p)]=dict(sha256=h,exact_keys=len(keys),digest_rows=len(vals),format="canonical-hex")
 # Independently bind all extra exact key sources enumerated in union receipt,
 # not just the caller's explicit list; fail closed if unavailable or changed.
 for v in extra:
  p=pathlib.Path(v["path"]).resolve();assert sha(p)==v["sha256"]
  keys,vals=path_keys(p);in_union(union,vals)
  assert len(keys)==v["key_count"]
  deps[str(p)]=dict(sha256=v["sha256"],exact_keys=len(keys),digest_rows=len(vals),format="canonical-hex")
 # Sealed Sample is separate V2 benchmark holdout, never training.
 sp,sh=pins(a.v2_sample_receipt);s=readj(sp)
 assert s["status"]=="V2_FINAL_KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING" and s["sealed_games"]==1000
 assert s["sealed_by_budget"]=={"10000":500,"20000":500}
 sample_p=sp.parent/"sealed-eval-only-full-paths.hex";sample_g=sp.parent/"sealed-source-gids.txt"
 assert sha(sample_p)==s["output"][sample_p.name]["sha256"] and sha(sample_g)==s["output"][sample_g.name]["sha256"]
 keys,vals=path_keys(sample_p);assert len(keys)==s["sealed_full_path_keys"];in_union(union,vals)
 gids=[int(g) for g in sample_g.read_text().splitlines()];assert len(gids)==len(set(gids))==1000
 next_state=readj(root/"night-status.json");assert next_state["status"]=="DEADLINE_COMPLETE" and next_state["next_wave"]>=206
 next_gid=3500000000+next_state["next_wave"]*100000;assert all(0<=g<next_gid for g in gids)
 deps[str(sample_p)]=dict(sha256=sha(sample_p),exact_keys=len(keys),digest_rows=len(vals),format="sealed-canonical-hex")
 # New paths all distinct and absent. Preserve old artifact files and authorizations.
 copy_d=root/f"known-all-digests-claimsafe-v2-{a.version}.u64"
 new_d=up if direct is not None else copy_d
 new_b=root/f"quarantine-base-gate-claimsafe-v2-{a.version}.json"
 new_g=root/f"quarantine-gate-claimsafe-v2-{a.version}.json"
 bind=root/f"prospective-production-binding-{a.version}.json"
 out=root/f"prospective-production-receipt-{a.version}.json"
 assert not any(p.exists()for p in (copy_d,new_b,new_g,bind,out))
 if direct is not None:
  # Source already materialized; reserve full 4GiB PLUS small new metadata margin.
  assert shutil.disk_usage(root).free>=4*1024**3+1024**2,"keep restart disk margin after union"
  assert direct_stat(root,up,a.union.rsplit("::",1)[0],old_d,uh)==direct,"direct union changed before binding"
 else:
  assert shutil.disk_usage(root).free>=4*1024**3+up.stat().st_size,"keep restart disk margin"
  with up.open("rb")as f,new_d.open("xb")as g:shutil.copyfileobj(f,g,1<<20)
 assert sha(new_d)==uh
 binding=dict(status="PROSPECTIVE_BOUND_KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING",owner_message=a.owner_message,prior_gate_sha=ph,prior_base_sha=sha(old_base),union_receipt_sha=rh,union_sha=uh,union_rows=len(union),v2_sample_receipt_sha=sh,sample_paths_sha=sha(sample_p),sample_source_gids_sha=sha(sample_g),sample_gid_count=len(gids),sample_path_key_count=len(keys),first_available_new_gid=next_gid,dependency_membership=deps,engine_sha=ENG,network_sha=NET,source_inventory=old["sources"],p0_pass=False,limitations=rec_limit)
 if direct is not None:binding['direct_immutable_union']=direct
 writej(bind,binding)
 base=copy.deepcopy(base);assert base["schema"]=="RAM72_G3_NIGHT_PRODUCTION_GATE_V1"
 base["known_all_digests"]={"path":new_d.relative_to(root).as_posix(),"sha256":uh}
 base["previous_gate_sha256"]=sha(old_base)
 base["added_eval_only_sources"][a.version]=sha(bind)
 base["prospective_production_binding"]={"path":bind.name,"sha256":sha(bind)}
 assert base["quarantine_only"] is True and base["p0_pass"] is False
 writej(new_b,base)
 gate=copy.deepcopy(old);gate.update(base);gate.update(schema="RAM72_G3_CLAIMSAFE_GATE_V2",scope="QUARANTINE_ONLY",base_gate={"path":new_b.name,"sha256":sha(new_b)},sources=old["sources"])
 writej(new_g,gate);gh=sha(new_g)
 verified,vc=gate_load(new_g,gh,"QUARANTINE_ONLY")
 assert verified["prospective_production_binding"]==base["prospective_production_binding"] and vc("known_all_digests")==new_d.resolve() and sha(vc("known_all_digests"))==uh
 if direct is not None:
  assert direct_stat(root,up,a.union.rsplit("::",1)[0],old_d,uh)==direct,"direct union changed during gate load"
  assert not copy_d.exists() and shutil.disk_usage(root).free>=4*1024**3,"no-copy/full restart reserve"
 receipt=dict(status="PROSPECTIVE_NOT_ACTIVATED_NO_TRAINING",base_gate_path=str(new_b),base_gate_sha=sha(new_b),gate_path=str(new_g),gate_sha=gh,digest_path=str(new_d),digest_sha=uh,digest_rows=len(union),binding_sha=sha(bind),sample_gid_count=len(gids),sample_path_count=len(keys),independent_gate_load="PASS",wall_seconds=time.monotonic()-t)
 if direct is not None:receipt.update(direct_immutable_union=direct,no_copy=True,digest_relative_path=direct["relative_path"])
 writej(out,receipt)
 if direct is not None:assert shutil.disk_usage(root).free>=4*1024**3,"full restart reserve after receipt"
 print(json.dumps(receipt,sort_keys=True),flush=True)
if __name__=="__main__":main()
