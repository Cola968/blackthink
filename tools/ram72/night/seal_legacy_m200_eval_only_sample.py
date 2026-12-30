"""Sealed 200-game independent M10/M20 audit sample, completed legacy waves206..234 only.
No database, engine, training or upload. --out omitted => read-only actual dry audit.
--expect-freeze binds exact dry selection and all archive/receipt SHA inputs for materialization.
"""
import argparse,collections,hashlib,io,json,os,pathlib,shutil,sys,time,zipfile
import numpy as np
B=pathlib.Path(__file__).resolve().parent
# Running source is materialized into the night directory, or set --night.
ap=argparse.ArgumentParser()
ap.add_argument("--night",type=pathlib.Path,required=True)
ap.add_argument("--out",type=pathlib.Path)
ap.add_argument("--expect-freeze")
a=ap.parse_args();B=a.night.resolve()
sys.path[:0]=[str(B),str(B/"claimsafe-v2")]
import final_mid_m10_m20_quarantine_delivery as A
import chess
def need(c,m):
 if not c:raise RuntimeError(m)
def sha(x):return A.sha(x)
def hx(x):return hashlib.sha256(x).hexdigest()
def js(x):return json.loads(x.read_bytes())
def enc(x):return (json.dumps(x,sort_keys=True,separators=(",",":"))+"\n").encode()
def digest_lines(xs):return hx(b"".join(xs))
start=time.monotonic();H=B/"handover-g3"
need(sha(B/"final_mid_m10_m20_quarantine_delivery.py")=="712ec6d3601e4a25dcfe04f6a336756efd2cb6ca17533edaac9a0bd07cbcc0cf","helper SHA")
gate=H/"quarantine-gate-claimsafe-v2-g4-mid-generated-night-20261230.json"
pool=B/"g4-own-g3-sensible-pool-20261230/production-pool/receipt.json"
variant=B/"claimsafe-mid-generated-v4-20261230/variant-manifest.json"
G="3c37b7a1c4e9a2d124ddcb50fcd6ffafbc8f77fa17f8475dd254258913f6a65d"
P="9d5d92eacf9a0a2c8aeb92ecb67bbe39c80b6ad9f4589ef0aa023b50322830de"
V="59a2e2a24f7e15177d2273b8886ac7d895ed8cd4ef0e57d369a92ef1514bb62e"
U="0c9a906f11b848dadba2169a87936e8e96871dfec1f58071561cdbf532aa7720"
need(sha(gate)==G and sha(pool)==P and sha(variant)==V,"gate/pool/variant pin")
from gate_v2 import gate_load
cfg,checked=gate_load(gate,G,"QUARANTINE_ONLY")
need(cfg["known_all_digests"]["sha256"]==U and cfg["engine"]["sha256"]==A.ENGINE and cfg["network"]["sha256"]==A.NETWORK,"base/teacher pin")
known=A.sorted_dig(checked("known_all_digests"));need(len(known)==28848045,"known count")
pr=js(pool);pp=pool.parent/"pool.jsonl";need(sha(pp)==pr["pool_sha"]=="0284acb56e8cbf1814c280282e29b99bc1304875c9f92b96999134ebef2dae5d" and pr["known_digest_sha"]==U,"pool bind")
poolrows=[json.loads(l)for l in pp.open()]
need(len(poolrows)==pr["pool_count"] and len({z["gid"]for z in poolrows})==len({z["feature_orbit"]for z in poolrows})==len(poolrows),"pool uniqueness")
vm=js(variant);need(vm["status"]=="MID_V1_SOURCE_ONLY_ISOLATED","variant kind")
for k,v in vm["variant_sources"].items():need(sha(variant.parent/k)==v,"variant source SHA")
binding=dict(variant="RAM72_MID_V1",variant_manifest_sha=V,variant_sources=vm["variant_sources"],pool_sha=pr["pool_sha"],pool_receipt_sha=P,known_digest_sha=U)
ctx=dict(pool=poolrows,digest=known,binding=binding)
SEED="OP3700-OPUS-MID-200-LEGACY206-234-v1"
def rank(*xs):return hx((SEED+":" + ":".join(map(str,xs))).encode())
def role(s):return "val" if int.from_bytes(hashlib.sha256(str(s).encode()).digest()[:8],"big")%100==7 else"train"
cands=collections.defaultdict(list);waves={};seen=set();counts=collections.Counter()
# Verify immutable archive + complete source members and select only games whose
# published BTD has at least one middle row. WDL is NOT read for selection.
for w in range(206,235):
 f=H/"runs"/f"wave-{w:03d}";vp=f/"verified/verified.json";vr=js(vp)
 need(vr["status"]=="VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY"and vr["schema"]==A.V4_SCHEMA and vr["gate_sha256"]==G and vr["mid_binding"]==binding and vr["sources"]==cfg["sources"],"legacy immutable wave bind "+str(w))
 z=B/f"mid-wave-{w:03d}-quarantine-verified.zip"
 e=dict(wave=w,receipt_sha=sha(vp),archive=str(z)+"::"+sha(z));audit=A.check_archive(f,e,vr)
 waves[w]=dict(entry=e,archive=audit,receipt=vr)
 mid=collections.Counter()
 need(set(vr["counts"])==set(vr["files"]),"BTD file list")
 for name,x in vr["files"].items():
  ro,bu,ph=A.meta_name(name);p=f/"verified"/name;d=A.rows(p)
  need(sha(p)==x["sha256"]and len(d)==x["rows"]==vr["counts"][name],"BTD count/hash")
  if ph=="mid":mid.update((int(g),bu,ro) for g in A.gidraw(d))
 for lane,ws in enumerate(vr["workers"]):
  need(ws["path"]==f"worker-{lane}","worker lane");fw=f/ws["path"];wp=fw/"receipt.json";wr=js(wp);bu=10000 if lane<2 else 20000
  need(sha(wp)==ws["receipt_sha256"] and wr["schema"]=="RAM72_CLAIMSAFE_WORKER_V2" and wr["status"]=="PRODUCED_CLAIMSAFE_V2" and wr["scope"]=="QUARANTINE_ONLY" and wr["mid_binding"]==binding and wr["gate_sha256"]==G and wr["sources"]==cfg["sources"] and wr["budget"]==ws["budget"]==bu and wr["source_sha256"]==binding["variant_sources"]["produce_mid.py"],"worker pin")
  lp=fw/"all-trajectories.jsonl";at=fw/"attempts.jsonl"
  need(sha(lp)==wr["ledger_sha256"] and sha(at)==wr["attempts_sha256"],"worker raw hashes")
  aa=[json.loads(l) for l in at.open()];need(len(aa)==wr["attempts"] and sum(t["nodes"] for t in aa)==wr["native_nodes"]==ws["nodes"],"worker totals")
  ln=0
  with lp.open("rb") as q:
   for j,l in enumerate(q):
    g=json.loads(l);t=aa[j];gid=g["game_id"];seed=g["seed"];ln+=1
    need(gid==t["gid"]==3500000000+w*100000+lane*10000+j and seed==t["seed"]==202612300000000000+w*100000+lane*10000+j and gid not in seen and g["budget"]==bu and g["eligibility"]==t["reason"],"trajectory identity")
    seen.add(gid);ro=role(seed)
    n=mid.pop((gid,bu,ro),0)
    if n:
     need(g["eligibility"]=="NATURAL_ELIGIBLE" and g["admitted_candidate_count"]>=n,"published GID eligibility")
     src=A.expected_prefix(g,t,ctx);source_gid=src["gid"];source_orbit=src["feature_orbit"]
     key=(bu,ro,w)
     cands[key].append(dict(wave=w,lane=lane,index=j,gid=gid,seed=seed,source_gid=source_gid,source_orbit=source_orbit,budget=bu,role=ro,mid_rows=n,line_sha=hx(l),rank=rank(gid)))
     counts[(bu,ro)]+=1
  need(ln==len(aa),"trajectory count")
 need(not mid,"unknown row GID or role")
 print(json.dumps({"wave":w,"candidates":sum(len(cands[k])for k in cands if k[2]==w),"elapsed":round(time.monotonic()-start,2)}),flush=True)
# deterministic wave rotation + within-wave SHA order; unique source GID AND orbit globally.
used_gid=set();used_source=set();used_orbit=set();chosen=[]
for bu in (10000,20000):
 for ro,target in (("val",20),("train",80)):
  ws=sorted(range(206,235),key=lambda w:rank("wave",bu,ro,w))
  lists={w:iter(sorted(cands[(bu,ro,w)],key=lambda x:x["rank"]))for w in ws}
  n=0
  while n<target:
   prev=n
   for w in ws:
    if n==target:break
    for c in lists[w]:
     if c["gid"] in used_gid or c["source_gid"] in used_source or c["source_orbit"] in used_orbit:continue
     chosen.append(c);used_gid.add(c["gid"]);used_source.add(c["source_gid"]);used_orbit.add(c["source_orbit"]);n+=1;break
   if n==prev:break
  print(json.dumps({"selection":str((bu,ro)),"target":target,"actual":n,"inventory":counts[(bu,ro)]}),flush=True)
need(len(chosen)==200,"insufficient stratified natural independent source games; no selection replacement")
chosen=sorted(chosen,key=lambda c:(c["wave"],c["lane"],c["index"]))
freeze=dict(seed=SEED,waves=[waves[w]["entry"]for w in range(206,235)],chosen=chosen,gate_sha=G,pool_receipt_sha=P,variant_sha=V,base_sha=U)
fr=enc(freeze);freeze_sha=hx(fr)
if a.out:need(a.expect_freeze==freeze_sha,"materialization requires exact frozen dry-run SHA")
if a.expect_freeze:need(a.expect_freeze==freeze_sha,"freeze mismatch")
paths=set();trajectory=[];attempts=[];rowmap=[];proofs=[];items={}
selby=collections.defaultdict(list)
for c in chosen:selby[c["wave"]].append(c)
for w,chosen_wave in sorted(selby.items()):
 f=H/"runs"/f"wave-{w:03d}";vr=waves[w]["receipt"];z=B/f"mid-wave-{w:03d}-quarantine-verified.zip"
 items[f"source/wave-{w}/verified.json"]=(f/"verified/verified.json").read_bytes()
 with zipfile.ZipFile(z)as zz:items[f"source/wave-{w}/archive-manifest.json"]=zz.read("archive-manifest.json")
 # index published rows for selected GIDs, store all middle+end by source file index.
 gids={c["gid"]for c in chosen_wave};btd=collections.defaultdict(list)
 for name,x in vr["files"].items():
  p=f/"verified"/name;d=A.rows(p)
  for i in np.flatnonzero(np.isin(A.gidraw(d),list(gids))):
   raw=d[i].tobytes();gid=int.from_bytes(raw[-4:],"little")
   btd[gid].append((name,int(i),raw,x["sha256"]))
 for lane in sorted({c["lane"]for c in chosen_wave}):
  fw=f/f"worker-{lane}";items[f"source/wave-{w}/worker-{lane}-receipt.json"]=(fw/"receipt.json").read_bytes()
  by={c["index"]:c for c in chosen_wave if c["lane"]==lane};aa=(fw/"attempts.jsonl").read_bytes().splitlines(keepends=True)
  with (fw/"all-trajectories.jsonl").open("rb")as q:
   for j,l in enumerate(q):
    if j not in by:continue
    c=by[j];need(hx(l)==c["line_sha"],"frozen raw line")
    g=json.loads(l);t=json.loads(aa[j]);gid=c["gid"]
    selected,cn,plies,parity,preh,sg=A.verify_trace(g,t,c["budget"],ctx,known)
    need(sg==c["source_gid"] and cn["NATURAL_ELIGIBLE"]==1,"independent natural eligibility")
    # independent packed exact legal board per ply and whole observed path.
    b=chess.Board(g["initial_fen"]);paths.add(A.independent_orbit(b));perply={}
    for i,x in enumerate(g["prefix"]+g["search"]):
     perply[i]=A.independent_orbit(b)
     m=b.parse_uci(x if isinstance(x,str)else x["uci"]);need(m in b.legal_moves,"direct legal replay");b.push(m);paths.add(A.independent_orbit(b))
    need(b.outcome(claim_draw=False).result()==g["result"],"natural outcome second replay")
    # strict exact byte + file + chronological subsequence. Equivalent duplicates
    # list explicit ambiguity if two raw admitted records have identical bytes.
    matches=collections.defaultdict(list)
    for k,n,raw,ply,s in selected:
     need(k==perply[ply] and s==sg,"selected path/source");matches[n].append((raw,ply,k))
    mapped=0;midmapped=0
    byfile=collections.defaultdict(list)
    for n,i,r,sh in btd[gid]:byfile[n].append((i,r,sh))
    for n,rs in byfile.items():
     old=-1
     for i,r,sh in sorted(rs):
      possibilities=[(u,ply,k)for u,(rr,ply,k)in enumerate(matches[n])if u>old and rr==r]
      need(bool(possibilities),"no exact chronological BTD source row")
      old,ply,k=possibilities[0];mapped+=1;midmapped+=A.meta_name(n)[2]=="mid"
      rowmap.append(dict(gid=gid,wave=w,file=n,row=i,file_sha=sh,raw_hex=r.hex(),source_ply=ply,canonical_orbit=k.hex(),equivalent_later_candidate_count=len(possibilities)-1))
    need(midmapped==c["mid_rows"] and mapped==len(btd[gid]),"published row mapping")
    trajectory.append(l);attempts.append(aa[j])
    proofs.append(dict(gid=gid,wave=w,worker=lane,source_line=j,line_sha=hx(l),attempt_sha=hx(aa[j]),source_gid=sg,source_orbit=c["source_orbit"],budget=c["budget"],role=c["role"],result=g["result"],natural_termination=g["termination"],legal_plies=plies,native_nodes=g["native_nodes"],claim_events=len(g["claims"]),raw_admitted=len(selected),published_rows=mapped,published_mid=midmapped))
need(len(proofs)==len(trajectory)==len(attempts)==200 and {p["gid"] for p in proofs}==used_gid,"complete selected sample")
generated=b"".join(f"{i}\n".encode()for i in sorted(used_gid));source=b"".join(f"{i}\n".encode()for i in sorted(used_source));held=b"".join(f"{i}\n".encode()for i in sorted(used_gid|used_source));keybytes=b"".join(k.hex().encode()+b"\n"for k in sorted(paths))
items.update({"freeze.json":fr,"games.jsonl":b"".join(trajectory),"attempts.jsonl":b"".join(attempts),"published-row-map.jsonl":b"".join(map(enc,rowmap)),"proofs.jsonl":b"".join(map(enc,proofs)),"sample-generated-gids.txt":generated,"sample-prefix-source-gids.txt":source,"whole-source-gids.txt":held,"eval-only-full-paths.hex":keybytes,"source/gate.json":gate.read_bytes(),"source/pool-receipt.json":pool.read_bytes(),"source/variant-manifest.json":variant.read_bytes(),"source/sample-source-pool-rows.jsonl":b"".join(enc(z)for z in poolrows if z["gid"]in used_source)})
summary=dict(status="SEALED_LEGACY_MID200_EVAL_ONLY_NO_TRAINING",freeze_sha=freeze_sha,game_count=200,generated_gid_count=len(used_gid),prefix_source_gid_count=len(used_source),whole_gid_count=len(used_gid|used_source),unique_full_path_orbits=len(paths),published_rows=len(rowmap),budget_role=sorted([(str(k),v)for k,v in collections.Counter((p["budget"],p["role"])for p in proofs).items()]),wave_counts=dict(collections.Counter(p["wave"]for p in proofs)),legal_plies=sum(p["legal_plies"]for p in proofs),native_nodes_original=sum(p["native_nodes"]for p in proofs),claim_events=sum(p["claim_events"]for p in proofs),outcomes=dict(collections.Counter(p["result"]for p in proofs)),candidate_counts=sorted([(str(k),v)for k,v in counts.items()]),files={n:{"sha256":hx(v),"bytes":len(v)} for n,v in sorted(items.items())},limitations=["Stratified 20 val+80 train per budget, wave round robin, not IID; no WDL filtering. Only legacy completed206..234. Distinct initial source GIDs and orbits across both budgets.","Every observed played board protected including initial and terminal. Ledger does not contain alternative internal PV/tree paths, hence no unknown paths inferred.","Selected exact original game/attempt lines provided, full archive/worker hashes independently checked in original cloud. Recipient cannot independently rehash complete ledger from sample alone; full original archived artifacts remain private and unchanged.","All generated and prefix-source GIDs held conservatively. Sample is EVAL_ONLY, no training or release authority. Full historical holdout completeness not asserted."])
# deterministic ZIP (fixed timestamps) only after complete checks, fresh directory and reserve.
if a.out:
 o=a.out.resolve();need(not o.exists() and shutil.disk_usage(o.parent).free>=3*1024**3+128*1024**2,"fresh output/disk hard reserve")
 need(sum(len(v)for v in items.values())<=64*1024**2,"compact sample bound")
 o.mkdir(mode=0o700)
 for n in ("whole-source-gids.txt","sample-generated-gids.txt","sample-prefix-source-gids.txt","eval-only-full-paths.hex","freeze.json"):(o/n).write_bytes(items[n])
 manifest=enc(summary);items["manifest.json"]=manifest;(o/"manifest.json").write_bytes(manifest)
 zp=o/"OP3700-MID200-EVAL-ONLY-QUARANTINE.zip"
 with zipfile.ZipFile(zp,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=5)as zz:
  for n,v in sorted(items.items()):
   info=zipfile.ZipInfo(n,date_time=(2026,12,30,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o600<<16;zz.writestr(info,v)
 with zipfile.ZipFile(zp)as zz:
  need(set(zz.namelist())==set(items)and all(hx(zz.read(n))==hx(v) for n,v in items.items()),"ZIP exact readback")
 print(json.dumps(dict(output=str(zp),sha256=sha(zp),bytes=zp.stat().st_size,manifest_sha=sha(o/"manifest.json"))),flush=True)
print(json.dumps({k:v for k,v in summary.items()if k!="files"}|{"whole_gid_sha":hx(held),"path_sha":hx(keybytes),"manifest_sha":hx(enc(summary)),"elapsed":time.monotonic()-start}),flush=True)

