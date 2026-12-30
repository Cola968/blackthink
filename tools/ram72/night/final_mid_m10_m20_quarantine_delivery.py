"""Final immutable M10/M20 quarantine aggregate. NO engine, live DB, controller,
upload or training. Build only on root-authorized copied terminal and pinned
archive/context inventory; independent reader is a separate command.
"""
import argparse,collections,copy,hashlib,json,os,pathlib,random,re,shutil,struct,sys,time,zipfile
import chess,numpy as np
from verify_night_selfplay import orbit,packed,board_from_key,phase
from claim_core import new_state,advance,claim_flags
P0=4789270
FIRST=206
ENGINE="2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa"
NETWORK="73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1"
V4_SCHEMA="RAM72_CLAIMSAFE_VERIFIED_V2"
V5_SCHEMA="RAM72_CLAIMSAFE_VERIFIED_MIDV5"
FIELDS=("gid","original_seed","source_budget","source_kind","source_worker_cpu","line_index","line_sha256","ledger_sha256","worker_receipt_sha256","ply","feature_orbit","root_score_budget")
REC=struct.Struct("<Q16shBBI")
# one provenance record per original admitted BTD row, no raw duplication
PROV=struct.Struct("<HIIIHB") # source file id,index,gid,prefix source gid,absolute ply,exclusive-combination mask
KEYREC=np.dtype([("key","V25"),("file","<u2"),("row","<u4"),("gid","<u4"),("role","u1")])
M_END=1;M_DIG=2;M_GID=4;M_PREFIX=8;M_PRIOR=16;M_DUPE=32
MASKS={"1":"not middle phase","2":"final known protected canonical digest","4":"whole generated or prefix-source GID hold","8":"new protected prefix path ply>=12: whole game","16":"exact prior equal-or-higher budget duplicate","32":"exact new duplicate, highest budget then earliest occurrence"}
def req(ok,msg):
 if not ok:raise RuntimeError(msg)
def sha(p):
 with pathlib.Path(p).open("rb")as f:return hashlib.file_digest(f,"sha256").hexdigest()
def hx(b):return hashlib.sha256(b).hexdigest()
def js(p):return json.loads(pathlib.Path(p).read_bytes())
def argspec(s):
 p,h=s.rsplit("::",1);p=pathlib.Path(p).resolve();req(sha(p)==h,"input SHA "+str(p));return p,h
def jwrite(p,x):
 with p.open("x")as f:json.dump(x,f,indent=2,sort_keys=True);f.write("\n")
def sorted_dig(p):
 req(p.stat().st_size%8==0,"digest width");a=np.memmap(p,dtype="<u8",mode="r");req(len(a)>0,"empty digest")
 for i in range(0,len(a)-1,1000000):
  z=a[i:min(i+1000001,len(a))];req(bool(np.all(z[1:]>z[:-1])),"digest order")
 return a
def membership(a,x):
 if not len(a):return np.zeros(len(x),dtype=bool)
 j=np.searchsorted(a,x);return (j<len(a))&(a[np.minimum(j,len(a)-1)]==x)
def dig(k):return int.from_bytes(hashlib.sha256(k).digest()[:8],"little")
def digs(k):return np.fromiter((dig(x)for x in k),dtype="<u8",count=len(k))
def hit(a,k):return bool(membership(a,np.array([dig(k)],dtype="<u8"))[0])
def subset(a,b):
 for i in range(0,len(b),1000000):req(bool(np.all(membership(a,b[i:i+1000000]))),"latest union missing original scope")
def gidraw(a):return np.ascontiguousarray(a[:,28:32]).view("<u4").ravel()
def rows(p):return np.frombuffer(p.read_bytes(),dtype=np.uint8).reshape(-1,32)
def meta_name(n):
 m=re.fullmatch(r"(?:ram-g4-v[12]-20261230-)?QUARANTINE-(train|val)-n(10000|20000)-(mid|end)\.btd",n);req(m is not None,"unknown BTD name/H40 "+n)
 role,b,ph=m.groups();return role,int(b),ph
def independent_packed(b):
 occ=0;n=bytearray(16)
 for i,(sq,p) in enumerate(sorted(b.piece_map().items())):
  occ|=1<<sq;n[i//2]|=(p.piece_type-1+(0 if p.color else 6))<<(4*(i%2))
 return struct.pack("<Q16sB",occ,n,int(not b.turn))
def independent_orbit(b):
 pos=[(sq,int(p.piece_type)-1+(0 if p.color else 6))for sq,p in b.piece_map().items()]
 keys=[]
 for flip,swap in ((0,False),(7,False),(56,True),(63,True)):
  occ=0;n=bytearray(16)
  for i,(s,v) in enumerate(sorted((s^flip,(t+6)%12 if swap else t)for s,t in pos)):
   occ|=1<<s;n[i//2]|=v<<(4*(i%2))
  keys.append(struct.pack("<Q16sB",occ,n,int((not b.turn)^swap)))
 return min(keys)
def own_phase(b):
 npm=sum(v*(len(b.pieces(t,True))+len(b.pieces(t,False)))for t,v in ((2,3),(3,3),(4,5),(5,9)))
 if npm<=12:return "end"
 if 13<=npm<=32 and b.fullmove_number>=12:return "mid"
 if b.fullmove_number>=17:return "mid"
 return "opening"
def row_bytes(b,cp,result,gid):
 k=independent_packed(b);v={"1-0":2,"1/2-1/2":1,"0-1":0}[result];stm=k[24]
 return k[:24]+struct.pack("<hBBI",cp,v if stm==0 else 2-v,stm,gid)
def histsha(root,h):return hx((root+"\n"+" ".join(h)).encode())
def safe_file(root,name):
 p=(root/name).resolve();req(p.is_relative_to(root.resolve()) and p.is_file(),"missing/escaped source "+str(name));return p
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
def load_contexts(path,latest,root):
 from gate_v2 import gate_load
 data=js(path);req(isinstance(data,list) and data,"empty context inventory");out={}
 for x in data:
  gp,gh=argspec(x["gate"]);pr,ph=argspec(x["pool_receipt"]);vm,vh=argspec(x["variant_manifest"])
  req(gp.parent==root,"gate root mismatch");cfg,checked=gate_load(gp,gh,"QUARANTINE_ONLY")
  req(cfg["engine"]["sha256"]==ENGINE and cfg["network"]["sha256"]==NETWORK,"teacher identity")
  dg=sorted_dig(checked("known_all_digests"));subset(latest,dg)
  p=js(pr);v=js(vm);req(p["status"]=="OWN_G3_MID_PREFIX_POOL_QUARANTINE_ONLY_NO_TRAINING" and p["source_kind"]=="OWN_G3_NEAR_BEST_PREFIX_GENERATION" and p["engine_sha"]==ENGINE and p["net_sha"]==NETWORK and p["known_digest_sha"]==cfg["known_all_digests"]["sha256"],"pool scope/identity")
  pool=pr.parent/"pool.jsonl";req(sha(pool)==p["pool_sha"],"pool SHA");rr=[json.loads(l)for l in pool.open()]
  req(len(rr)==p["pool_count"]==p["source_gid_count"]==p["root_orbits"] and len({z["gid"]for z in rr})==len(rr) and len({z["feature_orbit"]for z in rr})==len(rr),"pool cardinality")
  vv=v["status"];req(vv in ("MID_V1_SOURCE_ONLY_ISOLATED","MID_V5_NOREUSE_ISOLATED"),"unknown variant")
  for n,s in v["variant_sources"].items():req(sha(safe_file(vm.parent,n))==s,"variant source SHA")
  names={"controller_mid.py","mid_prefix.py","produce_mid.py"}if vv=="MID_V1_SOURCE_ONLY_ISOLATED"else{"controller_mid_v5.py","mid_v5_common.py","produce_mid_v5.py"}
  req(set(v["variant_sources"])==names,"variant source schema")
  for z in rr:
   req(all(k in z for k in FIELDS)and z["source_kind"]==p["source_kind"]and 12<=len(z["prefix"])==z["ply"]<=20 and abs(z["own_root_cp"])<=150,"pool record")
   b=chess.Board()
   for u in z["prefix"]:
    req(b.outcome(claim_draw=False)is None,"prefix after terminal");b.push(b.parse_uci(u))
    if b.ply()>=12:req(not hit(dg,independent_orbit(b)),"old protected pool path")
   req(b.outcome(claim_draw=False)is None and b.fen()==z["fen"] and independent_orbit(b).hex()==z["feature_orbit"],"pool history")
  binding=dict(variant="RAM72_MID_V1"if vv=="MID_V1_SOURCE_ONLY_ISOLATED"else"RAM72_MID_V5_NOREUSE",variant_manifest_sha=vh,variant_sources=v["variant_sources"],pool_sha=p["pool_sha"],pool_receipt_sha=ph,known_digest_sha=p["known_digest_sha"])
  k=(gh,ph,vh);req(k not in out,"duplicate context");out[k]=dict(cfg=cfg,digest=dg,pool=rr,binding=binding,variant=vv,paths=x)
 return out
def context_for(r,contexts):
 b=r["mid_binding"];k=(r["gate_sha256"],b["pool_receipt_sha"],b["variant_manifest_sha"]);req(k in contexts,"unknown wave context")
 c=contexts[k];req(b==c["binding"]and r["sources"]==c["cfg"]["sources"],"wave source binding");schema=r["schema"]
 req((schema==V4_SCHEMA and b["variant"]=="RAM72_MID_V1")or(schema==V5_SCHEMA and b["variant"]=="RAM72_MID_V5_NOREUSE"),"schema/variant mismatch");return c
def check_archive(folder,entry,r):
 arc,h=argspec(entry["archive"]);req(sha(folder/"verified/verified.json")==entry["receipt_sha"],"wave receipt SHA")
 with zipfile.ZipFile(arc)as z:
  m=json.loads(z.read("archive-manifest.json"))
  if r["schema"]==V4_SCHEMA:req(m["status"]=="ARCHIVED_VERIFIED_MID_QUARANTINE_ONLY"and m["verified_receipt_sha"]==entry["receipt_sha"]and m["mid_binding"]==r["mid_binding"],"V4 archive binding")
  else:req(m["status"]=="ARCHIVED_MID_V5_QUARANTINE_ONLY_NO_TRAINING"and m["receipt_sha"]==entry["receipt_sha"]and m["binding"]==r["mid_binding"]and m["plan_sha"]==r["plan_sha"],"V5 archive binding")
  req(m["wave"]==entry["wave"]and m["budget_counts"]==r["budgets"],"archive wave/budget")
  fm=m["files_sha256"];req(set(z.namelist())==set(fm)|{"archive-manifest.json"}and len(z.namelist())==len(set(z.namelist())),"archive contents")
  mandatory={"verified/verified.json"}|{"verified/"+n for n in r["files"]}
  for w in r["workers"]:
   mandatory.update(w["path"]+"/"+n for n in ("receipt.json","all-trajectories.jsonl","attempts.jsonl"))
   if r["schema"]==V5_SCHEMA:mandatory.add(w["path"]+"/starts.jsonl")
   mandatory.add(w["path"]+".log")
  if r["schema"]==V5_SCHEMA:
   mandatory|={"source-plan.json","workers-started.json","workers-ended.json"}
   for w in r["workers"]:
    i=int(w["path"].split("-")[-1]);mandatory|={f"spawn-intent-{i}.json",f"spawn-receipt-{i}.json"}
  req(mandatory==set(fm),"archive missing/extra file scope")
  for n,s in fm.items():
   p=safe_file(folder,n);req(sha(p)==s,"raw/source/archive file mismatch "+n)
   # Exact byte-stream hash of archived member, no extraction/duplicate archive.
   with z.open(n)as f:req(hashlib.file_digest(f,"sha256").hexdigest()==s,"archive member SHA "+n)
 return dict(path=str(arc),sha256=h,receipt_sha=entry["receipt_sha"],file_count=len(fm),bytes=arc.stat().st_size)
def expected_prefix(g,att,ctx,ass=None,starts=None):
 b=g["budget"];p=ctx["pool"]
 if ass is None:
  i=int.from_bytes(hashlib.sha256(("G4-MID-OWN-G3:"+str(g["seed"])).encode()).digest()[:8],"big")%len(p);z=p[i]
 else:
  j=att["index"];s=ass["sources"][j];z=p[s["index"]]
  req([int(z["gid"]),z["feature_orbit"]]==[s["gid"],s["orbit"]],"V5 plan source identity")
  expected=dict(index=j,gid=ass["game_id_base"]+j,seed=ass["seed_base"]+j,source=[int(z["gid"]),z["feature_orbit"]],source_index=s["index"],budget=b,plan_sha=att["plan_sha"])
  req(starts[j]==expected and g["source_assignment"]==expected and all(att[k]==v for k,v in expected.items()),"V5 START/trajectory/plan binding")
 req(g["prefix"]==z["prefix"] and g["prefix_source"]=={k:z[k]for k in FIELDS},"prefix source binding")
 return z
def verify_trace(g,a,budget,ctx,latest,ass=None,starts=None):
 req(g["schema"]=="RAM72_CLAIMSAFE_LEDGER_V2"and g["scope"]=="QUARANTINE_ONLY"and g["policy"]=="NATURAL_TERMINAL_HOLD_DECISIVE_LOSER_CLAIM_V1"and g["fixture"]is False and g["initial_fen"]==chess.STARTING_FEN,"ledger policy")
 gid=g["game_id"];seed=g["seed"]
 req(gid==a["gid"]and seed==a["seed"]and budget==g["budget"]and g["native_nodes"]==a["nodes"]and g["eligibility"]==a["reason"] and 12<=len(g["prefix"])<=20 and len(g["search"])<=400,"trace/attempt identity")
 z=expected_prefix(g,a,ctx,ass,starts);source_gid=int(z["gid"])
 b,rep,dup=new_state(chess.Board());hist=[];events={e["ply"]:e for e in g["claims"]};req(len(events)==len(g["claims"]),"duplicate claims")
 rng=random.Random(seed^0x9E3779B97F4A7C15);cnt=collections.Counter();selected=[];nnode=0;prefix_new=False;parity=0
 split="val"if int.from_bytes(hashlib.sha256(str(seed).encode()).digest()[:8],"big")%100==7 else"train"
 plen=len(g["prefix"]);old=ctx["digest"]
 for i,x in enumerate(g["prefix"]+g["search"]):
  pr=i<plen;u=x if pr else x["uci"];m=b.parse_uci(u)
  req(m in b.legal_moves and not b.is_insufficient_material()and b.halfmove_clock<150 and rep[b._transposition_key()]<5,"illegal or after automatic terminal")
  flags=claim_flags(b,rep,dup,has_actual_legal_next=True);e=events.pop(i,None);req(bool(flags)==bool(e),"claim missing/spurious")
  if flags:
   req(e["fen"]==b.fen()and e["side"]==("W"if b.turn else"B")and e["history_sha"]==histsha(g["initial_fen"],hist)and e["stage"]==("PREFIX"if pr else"SEARCH")and e["decision"]=="DEFER_TO_NATURAL"and e["witnesses"]==flags,"claim witness/history")
   req(bool({"FIFTY_CURRENT","FIFTY_PROSPECTIVE"}&flags.keys())==b.can_claim_fifty_moves()and bool({"THREEFOLD_CURRENT","THREEFOLD_PROSPECTIVE"}&flags.keys())==b.can_claim_threefold_repetition(),"independent claim parity")
   if pr:req(all(e[k]is None for k in("completed_score","completed_depth","aligned","nodes")),"prefix cannot supply label")
   else:req(e["completed_depth"]==x["completed_depth"]and e["aligned"]==x["aligned"]and e["nodes"]==x["nodes"]and ((x["cp"]is None and abs(e["completed_score"])>=31999)or e["completed_score"]==x["cp"]),"claim search provenance")
  if not pr:
   n=x["nodes"];cp=x["cp"];dep=x["completed_depth"];aligned=x["aligned"]
   req(type(n)is int and 0<n<=budget+max(64,budget//100)and type(dep)is int and dep>=0 and type(aligned)is bool and(cp is None or(type(cp)is int and abs(cp)<31999)),"search schema")
   nnode+=n;cnt["misaligned"]+=not aligned;ph=own_phase(b);quiet=not b.is_check()and not b.is_capture(m)and not m.promotion and b.halfmove_clock<80
   expected=(quiet and aligned and dep>0 and cp is not None and abs(cp)<4000 and n>=budget and ph in("mid","end")and(ph=="end"or rng.random()<.55)and(abs(cp)<=1000 or rng.random()<.3))
   req(type(x["sel"])is bool and type(x["protected_rejected"])is bool and not(x["sel"]and x["protected_rejected"])and bool(expected)==(x["sel"]or x["protected_rejected"]),"selection RNG/provenance")
   if expected:
    k=independent_orbit(b);req(hit(old,k)==x["protected_rejected"],"historical gate mismatch")
    if(gid+i)%97==0:
     req(k==orbit(b)and own_phase(b)==phase(b)and independent_packed(b)==packed(b),"encoder parity");parity+=1
    if x["protected_rejected"]:cnt["protected_rejected"]+=1
    else:
     cnt["raw_candidates"]+=1
     rec=None if g["result"]is None else row_bytes(b,cp,g["result"],gid)
     selected.append((k,f"QUARANTINE-{split}-n{budget}-{ph}.btd",rec,i,source_gid))
  rep,dup=advance(b,m,rep,dup);hist.append(u)
  if pr and b.ply()>=12:
   k=independent_orbit(b);req(not hit(old,k),"old protected source prefix");prefix_new|=hit(latest,k)
 req(not events and g["final_fen"]==b.fen()and g["final_history_sha"]==histsha(g["initial_fen"],hist)and nnode==g["native_nodes"]and cnt["raw_candidates"]==g["raw_candidate_count"],"final history/receipt")
 o=b.outcome(claim_draw=False)
 if o is None:req(g["result"]is None and g["termination"]in("DEADLINE","PLY_CAP"),"unresolved result");status="UNRESOLVED_REJECT"
 else:
  req(g["result"]==o.result()and g["termination"]==o.termination.name,"natural outcome")
  win=None if o.winner is None else("W"if o.winner else"B")
  status="HELD_AMBIGUOUS"if win and any(e["side"]!=win for e in g["claims"])else"NATURAL_ELIGIBLE"
 req(g["eligibility"]==status and g["admitted_candidate_count"]==(len(selected)if status=="NATURAL_ELIGIBLE"else 0),"held/unresolved admission")
 cnt[status]+=1;cnt["admitted_candidates"]+=g["admitted_candidate_count"]
 return (selected if status=="NATURAL_ELIGIBLE"else []),cnt,len(hist),parity,prefix_new,source_gid
def validate_v5(folder,r,ctx,wave):
 pp=folder/"source-plan.json";req(sha(pp)==r["plan_sha"]and sha(folder/"workers-started.json")==r["worker_start_receipt_sha"]and sha(folder/"workers-ended.json")==r["worker_end_receipt_sha"],"V5 plan/start/end hash")
 p=js(pp);s=js(folder/"workers-started.json");e=js(folder/"workers-ended.json")
 req(p["scope"]=="QUARANTINE_ONLY"and p["wave"]==wave and p["gate_sha"]==r["gate_sha256"]and p["binding"]==r["mid_binding"]and not e["launch_failed"]and e["all_worker_groups_empty"],"V5 completed plan")
 assignments={x["lane"]:x for x in p["assignments"]};ids={x["lane"]:x for x in s["workers"]};ends={x["lane"]:x for x in e["results"]}
 req(set(assignments)==set(ids)==set(ends)and len(assignments)==len(p["assignments"])==len(r["workers"]),"V5 lane inventory")
 sources=collections.defaultdict(set)
 for lane,a in assignments.items():
  req(lane in(0,1,2)and a["budget"]in(10000,20000)and a["game_id_base"]==3500000000+wave*100000+lane*10000 and a["seed_base"]==202612300000000000+wave*100000+lane*10000,"V5 namespace")
  x,y=ids[lane],ends[lane];ip=folder/f"spawn-intent-{lane}.json";rp=folder/f"spawn-receipt-{lane}.json";i=js(ip);j=js(rp);ident=x["identity"]
  req(i==dict(lane=lane,plan_sha=r["plan_sha"],cmd=x["cmd"],start_new_session=True)and j==dict(lane=lane,plan_sha=r["plan_sha"],intent_sha=sha(ip),identity=ident)and x["intent_sha"]==sha(ip)and x["spawn_receipt_sha"]==sha(rp)and y["identity"]==ident and y["exit"]==0 and not y["group_survivors"]and ident["pid"]==ident["pgid"]and ident["start_ticks"]>0,"V5 process receipt")
  for q in a["sources"]:
   z=ctx["pool"][q["index"]];k=(q["gid"],q["orbit"]);req(k==(z["gid"],z["feature_orbit"])and k not in sources[a["budget"]],"V5 reserved source duplicate/identity");sources[a["budget"]].add(k)
 return assignments,ids
def wave_audit(folder,entry,contexts,latest,held,all_gids,all_seeds,v5_consumed,file_base):
 v=folder/"verified/verified.json";r=js(v);wave=entry["wave"]
 req(r["schema"] in(V4_SCHEMA,V5_SCHEMA)and r["status"]=="VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY","uncompleted/unknown wave")
 ctx=context_for(r,contexts);a=check_archive(folder,entry,r);v5=r["schema"]==V5_SCHEMA
 assignments,ids=validate_v5(folder,r,ctx,wave)if v5 else ({},{})
 files=[];byname={};pos=collections.Counter();stats=collections.Counter();native=plies=parity=0;gidholds=set();prefixholds=set();accepted_by_budget=collections.Counter();worker_proof=[]
 req(set(r["counts"])==set(r["files"]),"wave file inventory")
 for name,x in sorted(r["files"].items()):
  role,budget,ph=meta_name(name);f=folder/"verified"/name;d=rows(f);req(sha(f)==x["sha256"]and len(d)==x["rows"]==r["counts"][name],"BTD hash/count")
  fi=len(files)+file_base;req(fi<65536,"source file id overflow")
  n=len(d);k=canon(d);fmeta=dict(id=fi,wave=wave,path=str(f),name=name,sha256=x["sha256"],rows=n,role=role,budget=budget,phase=ph)
  obj=dict(meta=fmeta,raw=d,keys=k.view("V25").ravel().copy(),gid=gidraw(d),source_gid=np.zeros(n,dtype="<u4"),ply=np.zeros(n,dtype="<u2"),mask=np.zeros(n,dtype="u1"))
  files.append(obj);byname[name]=obj
 workers=r["workers"];req(len(workers)==(len(assignments)if v5 else 3),"worker count")
 for iw,w in enumerate(workers):
  lane=int(w["path"].split("-")[-1]);req(w["path"]==f"worker-{lane}"and lane==(iw if not v5 else lane),"worker order")
  f=folder/w["path"];wp=f/"receipt.json";x=js(wp);schema="RAM72_CLAIMSAFE_WORKER_MIDV5"if v5 else"RAM72_CLAIMSAFE_WORKER_V2";st="PRODUCED_CLAIMSAFE_MIDV5"if v5 else"PRODUCED_CLAIMSAFE_V2"
  budget=w["budget"];req(x["schema"]==schema and x["status"]==st and x["scope"]=="QUARANTINE_ONLY"and x["budget"]==budget and budget in(10000,20000)and x["mid_binding"]==r["mid_binding"]and x["gate_sha256"]==r["gate_sha256"]and x["sources"]==r["sources"]and sha(wp)==w["receipt_sha256"]and x["source_sha256"]==r["mid_binding"]["variant_sources"]["produce_mid_v5.py"if v5 else"produce_mid.py"],"worker receipt/source binding")
  gid0=3500000000+wave*100000+lane*10000;seed0=202612300000000000+wave*100000+lane*10000
  req(x["game_id_base"]==gid0 and x["seed_base"]==seed0 and (v5 or budget==(10000 if lane<2 else 20000)),"worker namespace/budget")
  attp=f/"attempts.jsonl";led=f/"all-trajectories.jsonl";req(sha(attp)==x["attempts_sha256"]and sha(led)==x["ledger_sha256"],"worker raw hashes")
  aa=[json.loads(l)for l in attp.open()];req(len(aa)==x["attempts"]and sum(a["nodes"]for a in aa)==x["native_nodes"]==w["nodes"],"worker attempt/node counts");native+=x["native_nodes"]
  starts=None;ass=None
  if v5:
   ass=assignments[lane];sp=f/"starts.jsonl";req(sha(sp)==x["starts_sha256"]and x["plan_sha"]==r["plan_sha"]and x["lane"]==lane and x["engine_context_closed"]is True and x["engine_returncode"]==0 and x["engine_pgid"]==ids[lane]["identity"]["pgid"]and x["engine_start_ticks"]>0 and ass["budget"]==budget,"V5 worker completion");starts=[json.loads(l)for l in sp.open()]
   req(len(starts)==len(aa)<=len(ass["sources"])and w["attempts"]==len(aa)and w["reserved"]==len(ass["sources"])and w["unstarted"]==len(ass["sources"])-len(aa),"V5 reservation counts")
  lookup={};wc=collections.Counter();before=sum(pos.values())
  for i,t in enumerate(aa):
   gid=t["gid"];seed=t["seed"];req(gid==gid0+i and seed==seed0+i and gid not in all_gids and seed not in all_seeds and t["reason"]in("NATURAL_ELIGIBLE","HELD_AMBIGUOUS","UNRESOLVED_REJECT"),"attempt ID/state")
   all_gids.add(gid);all_seeds.add(seed);lookup[gid]=t
   if v5:
    req(t["index"]==i and t["plan_sha"]==r["plan_sha"]and set(t)==set(starts[i])|{"nodes","reason"},"V5 attempt journal schema")
    q=tuple(starts[i]["source"]);req(q not in v5_consumed[budget],"V5 repeated started source");v5_consumed[budget].add(q)
  with led.open()as f0:
   for j,l in enumerate(f0):
    g=json.loads(l);gid=g["game_id"];t=lookup.pop(gid,None);req(t is not None and j<len(aa) and gid==aa[j]["gid"],"ledger/attempt order mismatch")
    selected,c,n,p,prehit,sg=verify_trace(g,t,budget,ctx,latest,ass,starts);wc.update(c);plies+=n;parity+=p
    whole=gid in held or sg in held
    if whole:gidholds.add(gid)
    if prehit:prefixholds.add(gid)
    # Exact published rows form a subsequence of raw admitted candidates
    # per original file. Historical global dedup may have removed extras.
    for k,name,record,ply,source_gid in selected:
     if name not in byname:continue
     z=byname[name];i=pos[name]
     if i>=len(z["raw"])or z["raw"][i].tobytes()!=record:continue
     req(z["keys"][i].tobytes()==k and int(z["gid"][i])==gid and 0<=source_gid<2**32,"exact selected BTD/source mismatch")
     z["source_gid"][i]=source_gid;z["ply"][i]=ply
     z["mask"][i]=(M_END if z["meta"]["phase"]!="mid"else 0)|(M_DIG if hit(latest,k)else 0)|(M_GID if whole else 0)|(M_PREFIX if prehit else 0)
     pos[name]+=1
  req(not lookup and dict(+wc)=={k:n for k,n in x["counts"].items()if n}=={k:n for k,n in w["counts"].items()if n},"raw policy counters")
  admitted=sum(pos.values())-before;req(admitted==w["accepted"],"worker admitted published count")
  accepted_by_budget[budget]+=admitted;stats.update(wc);worker_proof.append(dict(worker=w["path"],receipt_sha=sha(wp),ledger_sha=sha(led),attempts_sha=sha(attp),attempts=len(aa),published=admitted))
  if v5:req(w["source_gids"]==[z["source"][0]for z in starts],"V5 source GID receipt")
 req(all(pos[n]==z["meta"]["rows"]for n,z in byname.items()),"unmatched original BTD rows")
 req(accepted_by_budget==collections.Counter({int(k):v for k,v in r["budgets"].items()}) and sum(pos.values())==r["policy_counts"]["admitted_candidates"]-r["dedup"],"wave budget/admission conservation")
 stats["dedup"]=r["dedup"];req(dict(+stats)=={k:n for k,n in r["policy_counts"].items()if n},"wave policy receipt mismatch")
 return files,dict(wave=wave,schema=r["schema"],archive=a,budget_counts=r["budgets"],phase_counts=r["counts"],policy_counts=r["policy_counts"],native_nodes=native,legal_plies=plies,encoder_parity=parity,whole_held_generated_gids=sorted(gidholds),prefix_new_held_generated_gids=sorted(prefixholds),raw_workers=worker_proof)
def prior_inventory(args,ind=False):
 result={10000:[],20000:[]};meta=[];pins={}
 for arg in args:
  p,h=argspec(arg);m=js(p);req(m["status"]=="QUARANTINE_ONLY_NO_TRAINING_RELEASE"and m["teacher_network_sha256"]==NETWORK,"prior scope/teacher")
  pins[str(p)]=h
  for n,x in sorted(m["files"].items()):
   if not n.endswith(".btd"):continue
   role,b,ph=meta_name(n);f=safe_file(p.parent,n);req(sha(f)==x["sha256"]and f.stat().st_size==32*x["rows"]==x["bytes"],"prior BTD hash")
   idx=len(meta);req(idx<65536,"prior file id");meta.append(dict(id=idx,path=str(f),name=n,sha256=x["sha256"],rows=x["rows"],role=role,budget=b,phase=ph))
   raw=rows(f);z=np.empty(len(raw),dtype=KEYREC)
   for i in range(0,len(raw),20000):
    a=raw[i:i+20000];z["key"][i:i+len(a)]=(canon_independent(a)if ind else canon(a)).view("V25").ravel()
   z["file"]=idx;z["row"]=np.arange(len(z),dtype="<u4");z["gid"]=gidraw(raw);z["role"]=int(role=="val");result[b].append(z)
 req(len(meta)==16,"expected exact prior V1+V2 16 BTD cells")
 for b,arr in result.items():
  a=np.concatenate(arr);a.sort(order=["key"]);req(len(a)==len(np.unique(a["key"])),"prior within-budget duplicate");result[b]=a
 req(not np.any(membership(result[10000]["key"],result[20000]["key"])),"prior cross-budget duplicate")
 return result,meta,pins
def prior_decisions(files,prior,pm):
 replacements=[];unexpected=collections.Counter()
 # Global new duplicates: only otherwise eligible mid rows. Same-budget earliest,
 # higher node budget preferred; any cross-role duplicate blocks entire derivative.
 winners={}
 for z in files:
  f=z["meta"]
  for i in np.flatnonzero(z["mask"]==0):
   k=z["keys"][i].tobytes();old=winners.get(k)
   if old:
    oz,j=old;of=oz["meta"];req(of["role"]==f["role"],"unexpected exact cross-role NEW duplicate: hold campaign")
    if of["budget"]>=f["budget"]:z["mask"][i]|=M_DUPE
    else:oz["mask"][j]|=M_DUPE;winners[k]=(z,int(i))
    unexpected["new_duplicate"]+=1
   else:winners[k]=(z,int(i))
 for z in files:
  f=z["meta"];ix=np.flatnonzero(z["mask"]==0);ks=z["keys"][ix]
  for b,p in prior.items():
   j=np.searchsorted(p["key"],ks);valid=j<len(p);j=np.minimum(j,len(p)-1);hits=valid&(p["key"][j]==ks)
   for row_index,prior_index in zip(ix[hits],j[hits]):
    x=p[prior_index];pr=pm[int(x["file"])]
    req(pr["role"]==f["role"],"unexpected exact cross-role prior duplicate: hold campaign")
    unexpected["cross_prior"]+=1
    if f["budget"]<=b:z["mask"][row_index]|=M_PRIOR
    else:replacements.append(dict(key=z["keys"][row_index].tobytes().hex(),prior_file=pr["name"],prior_file_sha=pr["sha256"],prior_index=int(x["row"]),prior_gid=int(x["gid"]),prior_budget=b,new_source_file=f["id"],new_source_index=int(row_index),new_gid=int(z["gid"][row_index]),new_budget=f["budget"],role=f["role"]))
 return replacements,dict(unexpected)
def load_inputs(a):
 term,th=argspec(a.terminal);state=js(term);req(state["status"]in("DEADLINE_COMPLETE","POOL_EXHAUSTED_COMPLETE","BOUNDARY_STOP_COMPLETE")and state["controller"]=="CLAIMSAFE_V2"and state["next_wave"]>=FIRST and state.get("no_active_workers",True)is True,"terminal state required")
 wi,wh=argspec(a.wave_index);entries=js(wi);req(isinstance(entries,list)and [x["wave"]for x in entries]==list(range(FIRST,state["next_wave"]))and entries,"noncontiguous/incomplete frozen wave inventory")
 kp,kh=argspec(a.known);kr,khr=argspec(a.known_receipt);rec=js(kr);req(rec["status"]in("KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING","V2_SUPPLEMENTAL_KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING"),"known scope")
 req(rec.get("union_sha",rec.get("new_union_sha"))==kh,"known union receipt SHA");known=sorted_dig(kp);req(len(known)==rec.get("union_rows",rec.get("new_union_digests")),"known union rows")
 held=set();pins={}
 for arg in a.hold_gids:
  p,h=argspec(arg);pins[str(p)]=h
  gids=[int(x)for x in p.read_text().splitlines()];req(all(0<=g<2**32 for g in gids)and len(gids)==len(set(gids)),"numeric whole hold scope");held.update(gids)
 req(bool(held),"whole held GID inventory required")
 reqkeys=dict(rec.get("extra_orbit_sources",{}))
 for z in rec.get("source_key_counts",[]):reqkeys[z["path"]]={"sha256":z["sha256"]}
 for arg in a.required_key:
  p,h=argspec(arg);reqkeys[str(p)]={"sha256":h}
 for name,x in reqkeys.items():
  p=pathlib.Path(name);req(sha(p)==x["sha256"],"known exact source SHA")
  kk={bytes.fromhex(l.strip())for l in p.open()};req(kk and all(len(k)==25 for k in kk),"known exact source key");subset(known,np.unique(digs(kk)))
 cp,ch=argspec(a.contexts);ctx=load_contexts(cp,known,a.root.resolve())
 return state,entries,known,held,ctx,dict(terminal=a.terminal,wave_index=a.wave_index,known=a.known,known_receipt=a.known_receipt,hold_gids=a.hold_gids,required_key=a.required_key,contexts=a.contexts,prior=a.prior,root=str(a.root.resolve()))
def build(a):
 t=time.monotonic();state,entries,known,held,contexts,inputs=load_inputs(a);req(not a.out.exists(),"output exists")
 prior,pm,pins=prior_inventory(a.prior)
 # All prior 4,546,536 rows inventoried, including val and end.
 req(sum(len(x)for x in prior.values())==4546536,"prior immutable snapshot size")
 total_expected=sum(state["totals"].values())-P0;req(total_expected>0,"empty production scope")
 req(shutil.disk_usage(a.out.parent).free>=3*1024**3+max(64*1024**2,total_expected*60),"3GiB hard reserve + prospective derivative")
 files=[];wr=[];gids=set();seeds=set();v5used=collections.defaultdict(set);bc=collections.Counter()
 for e in entries:
  folder=a.root/"runs"/f"wave-{e['wave']:03d}"
  req(folder.is_dir(),"missing wave folder");fs,w=wave_audit(folder,e,contexts,known,held,gids,seeds,v5used,len(files));files.extend(fs);wr.append(w);bc.update({int(k):v for k,v in w["budget_counts"].items()})
  print(json.dumps(dict(wave=e["wave"],published=sum(w["budget_counts"].values()),legal_plies=w["legal_plies"],elapsed=time.monotonic()-t)),flush=True)
 req(sum(bc.values())==total_expected and bc==collections.Counter({10000:state["totals"]["10000"]-3050335,20000:state["totals"]["20000"]-1738935}),"terminal totals mismatch")
 replacements,unexpected=prior_decisions(files,prior,pm)
 # No files emitted until all waves verified and cross-role conflict checks pass.
 a.out.mkdir(parents=True,exist_ok=False);prov=a.out/"source-dispositions.bin";rf=a.out/"prior-lower-budget-removals.jsonl"
 with rf.open("x")as f:
  for x in replacements:f.write(json.dumps(x,sort_keys=True,separators=(",",":"))+"\n")
 outfiles={name:(a.out/name).open("xb")for name in [f"QUARANTINE-{role}-n{b}-mid.btd"for role in("train","val")for b in(10000,20000)]}
 cells=collections.defaultdict(collections.Counter);wave_counts=collections.defaultdict(collections.Counter);allmask=collections.Counter();retkeys=[];srcmeta=[]
 try:
  with prov.open("xb")as p:
   for z in files:
    f=z["meta"];n=f["rows"];m=z["mask"];req(len(m)==n and np.all(z["source_gid"]>0),"missing provenance")
    for i in range(n):p.write(PROV.pack(f["id"],i,int(z["gid"][i]),int(z["source_gid"][i]),int(z["ply"][i]),int(m[i])))
    c=collections.Counter(map(int,m));allmask.update(c)
    cell=f"{f['role']}/{f['budget']}/{f['phase']}";cells[cell].update(c);wave_counts[str(f["wave"])+"/"+cell].update(c)
    keep=m==0;req(not np.any(keep)or f["phase"]=="mid","end row leakage")
    if np.any(keep):
     outfiles[f["name"]].write(z["raw"][keep].tobytes());retkeys.append(z["keys"][keep].copy())
    srcmeta.append(dict(f,exclusive_masks=dict(c),retained=int(keep.sum())))
 finally:
  for x in outfiles.values():x.flush();os.fsync(x.fileno());x.close()
 req(sum(allmask.values())==total_expected and prov.stat().st_size==PROV.size*total_expected,"disposition conservation")
 keys=np.sort(np.concatenate(retkeys))if retkeys else np.empty(0,dtype="V25");req(len(keys)==allmask[0] and len(np.unique(keys))==len(keys),"final exact dedup")
 kf=a.out/"retained-feature-orbits.bin";kf.write_bytes(keys.tobytes())
 # Raw provenance archived per original wave only; no data duplication.
 manifest=dict(status="MID_FINAL_KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING",inputs=inputs,terminal_next_wave=state["next_wave"],input_rows=total_expected,retained_rows=allmask[0],held_rows=total_expected-allmask[0],exclusive_masks=dict(allmask),mask_legend=MASKS,by_cell={k:dict(v)for k,v in cells.items()},by_wave_cell={k:dict(v)for k,v in wave_counts.items()},wave_proofs=wr,source_files=srcmeta,prior_files=pm,prior_input_pins=pins,prior_exact_overlap_events=unexpected,prior_removals_count=len(replacements),prior_removals_sha=sha(rf),source_dispositions_sha=sha(prov),source_disposition_struct="<HIIIHB source_file_id,row_index,generated_gid,prefix_source_gid,absolute_ply,mask",retained_keys_sha=sha(kf),known_digest_rows=len(known),held_gid_count=len(held),output_files={n:dict(sha256=sha(a.out/n),rows=(a.out/n).stat().st_size//32,bytes=(a.out/n).stat().st_size)for n in outfiles},wall_seconds=time.monotonic()-t,limitations="Quarantine-only. No end rows, no H40, no foreign labels, no WDL/CP rewrites. All prior/production data immutable. Any prior-lower-budget removal sidecar must be applied BEFORE combining datasets; cross-role hits block build. Known scope remains incomplete; no training release. Separate independent reread required.")
 jwrite(a.out/"manifest.json",manifest);print(json.dumps({k:v for k,v in manifest.items()if k not in("wave_proofs","source_files","prior_files","by_wave_cell","inputs")},sort_keys=True),flush=True)
def reader(a):
 from types import SimpleNamespace
 p,h=argspec(a.manifest);o=p.parent;m=js(p);req(m["status"]=="MID_FINAL_KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING","manifest scope")
 inp=m["inputs"];root=pathlib.Path(inp["root"])
 i=SimpleNamespace(**dict(inp,root=root));state,entries,known,held,contexts,_=load_inputs(i)
 req(sha(o/"source-dispositions.bin")==m["source_dispositions_sha"]and sha(o/"prior-lower-budget-removals.jsonl")==m["prior_removals_sha"]and sha(o/"retained-feature-orbits.bin")==m["retained_keys_sha"],"derivative provenance SHA")
 # Independent packed row encoder: expand 64 squares, transform, repack.
 prior,pm,pins=prior_inventory(i.prior,ind=True);req(pm==m["prior_files"]and pins==m["prior_input_pins"],"prior inventory changed")
 info={}
 for w in m["wave_proofs"]:
  f=root/"runs"/f"wave-{w['wave']:03d}";r=js(f/"verified/verified.json");ctx=context_for(r,contexts)
  for z in w["raw_workers"]:
   q=f/z["worker"];led=q/"all-trajectories.jsonl";req(sha(led)==z["ledger_sha"]and sha(q/"receipt.json")==z["receipt_sha"]and sha(q/"attempts.jsonl")==z["attempts_sha"],"reader raw provenance SHA")
   for l in led.open():
    g=json.loads(l)
    if g["eligibility"]!="NATURAL_ELIGIBLE":continue
    gid=g["game_id"];req(gid not in info,"reader duplicate generated GID");sg=int(g["prefix_source"]["gid"]);b=chess.Board();pre=False
    for u in g["prefix"]:
     b.push(b.parse_uci(u))
     if b.ply()>=12:pre|=hit(known,orbit(b))
    # Compact label map for each selected legal searched ply, no giant histories retained.
    labels={}
    for q0,x in enumerate(g["search"],len(g["prefix"])):
     if x["sel"]:labels[q0]=(x["cp"],g["result"],bool((q0%2)==1))
    info[gid]=dict(source_gid=sg,pre=pre,labels=labels,budget=g["budget"])
 files=[];stored=[];prov=o/"source-dispositions.bin";kseen=collections.Counter()
 with prov.open("rb")as f:
  for z in m["source_files"]:
   path=pathlib.Path(z["path"]);req(sha(path)==z["sha256"],"reader original BTD SHA")
   raw=rows(path);req(len(raw)==z["rows"],"reader source rows")
   keys=canon_independent(raw).view("V25").ravel().copy();gids=gidraw(raw)
   n=len(raw);sg=np.zeros(n,dtype="<u4");pl=np.zeros(n,dtype="<u2");masks=np.zeros(n,dtype="u1");actual=np.zeros(n,dtype="u1")
   for j in range(n):
    b=f.read(PROV.size);req(len(b)==PROV.size,"truncated disposition");sid,ix,gid,src,ply,mask=PROV.unpack(b);req(sid==z["id"]and ix==j and gid==int(gids[j]) and gid in info,"reader disposition row/GID")
    g=info[gid];req(src==g["source_gid"]and g["budget"]==z["budget"]and ply in g["labels"],"reader source GID/ply provenance")
    cp,result,stm=g["labels"][ply];v={"1-0":2,"1/2-1/2":1,"0-1":0}[result];_,_,storedcp,wdl,stm0,gid0=REC.unpack(raw[j]);req(cp==storedcp and stm0==int(stm)and wdl==(v if not stm else 2-v) and gid0==gid,"reader raw label/result perspective")
    sg[j]=src;pl[j]=ply;actual[j]=mask
    masks[j]=(M_END if z["phase"]!="mid"else 0)|(M_DIG if hit(known,keys[j].tobytes())else 0)|(M_GID if gid in held or src in held else 0)|(M_PREFIX if g["pre"]else 0)
   files.append(dict(meta=z,raw=raw,keys=keys,gid=gids,source_gid=sg,ply=pl,mask=masks));stored.append(actual)
  req(f.read(1)==b"","extra disposition data")
 rep,unexpected=prior_decisions(files,prior,pm)
 expectedrep=[json.loads(l)for l in(o/"prior-lower-budget-removals.jsonl").open()];req(rep==expectedrep and unexpected==m["prior_exact_overlap_events"],"reader prior cross-dedup mismatch")
 streams={n:(o/n).open("rb")for n in m["output_files"]};kk=[];counts=collections.Counter()
 try:
  for z,actual in zip(files,stored):
   req(np.array_equal(z["mask"],actual),"reader independent disposition mismatch")
   counts.update(map(int,actual));keep=actual==0
   if np.any(keep):
    n=z["meta"]["name"];req(n in streams and z["meta"]["phase"]=="mid","reader role/phase leakage");b=z["raw"][keep].tobytes();req(streams[n].read(len(b))==b,"reader retained byte sequence mismatch");kk.append(z["keys"][keep].copy())
  for n,s in streams.items():
   req(s.read(1)==b""and sha(o/n)==m["output_files"][n]["sha256"],"reader output count/SHA")
 finally:
  for s in streams.values():s.close()
 keys=np.sort(np.concatenate(kk))if kk else np.empty(0,dtype="V25")
 req(len(keys)==m["retained_rows"]==counts[0] and len(np.unique(keys))==len(keys)and keys.tobytes()==(o/"retained-feature-orbits.bin").read_bytes()and dict(counts)=={int(k):v for k,v in m["exclusive_masks"].items()},"reader aggregate mismatch")
 proof=dict(status="INDEPENDENT_MID_QUARANTINE_VERIFIED_NO_TRAINING",manifest_sha=h,input_rows=sum(counts.values()),retained_rows=len(keys),held_rows=sum(counts.values())-len(keys),zero_final_known_or_whole_gid_or_prefix_hold_overlap=True,zero_unresolved_cross_prior_after_required_sidecar=True,prior_replacements_required=len(rep),retained_keys_sha=m["retained_keys_sha"],raw_prefix_source_gids_verified=len(info))
 jwrite(a.proof,proof);print(json.dumps(proof,sort_keys=True),flush=True)
def selftest():
 b=chess.Board()
 for u in ("e2e4","e7e5","g1f3","b8c6","f1b5","a7a6","b5a4","g8f6","e1g1","f8e7","f1e1","b7b5"):b.push_uci(u)
 k=independent_orbit(b);req(k==orbit(b),"synthetic canonical");r=row_bytes(b,135,"1-0",1234)
 req(REC.unpack(r)[2:]==(135,2,0,1234),"synthetic exact BTD")
 x=np.frombuffer(r,dtype=np.uint8).reshape(1,32);req(canon(x).tobytes()==canon_independent(x).tobytes()==k,"independent encoder parity")
 # Mirror black STM and perspective, plus illegal nibble input rejected.
 mb=b.mirror();rr=row_bytes(mb,-135,"1-0",1235);req(REC.unpack(rr)[2:]==(-135,0,1,1235),"STM WDL parity")
 bad=x.copy();bad[0,8]=255
 try:canon(bad);raise RuntimeError("malformed BTD accepted")
 except AssertionError:pass
 def zz(budget,role,fileid,gid,mask=0):
  return dict(meta=dict(id=fileid,budget=budget,role=role),keys=np.frombuffer(k,dtype="V25").copy(),gid=np.array([gid],dtype="<u4"),mask=np.array([mask],dtype="u1"))
 prior={10000:np.empty(0,dtype=KEYREC),20000:np.empty(0,dtype=KEYREC)}
 # empty prior arrays handled by actual prior inventory (always nonempty); fabricate unrelated prior keys.
 other=bytes([0xff])*25;pr=np.zeros(1,dtype=KEYREC);pr["key"]=np.frombuffer(other,dtype="V25");pr["file"]=0;pr["role"]=0
 prior={10000:pr.copy(),20000:pr.copy()};pm=[dict(role="train",name="prior",sha256="0"*64)]
 a=zz(10000,"train",1,100);c=zz(20000,"train",2,101);rep,e=prior_decisions([a,c],prior,pm);req(a["mask"][0]==M_DUPE and c["mask"][0]==0 and not rep,"higher budget exact duplicate")
 # Protected/held row cannot win over eligible row.
 a=zz(20000,"train",1,100,M_DIG|M_GID);c=zz(10000,"train",2,101);prior_decisions([a,c],prior,pm);req(a["mask"][0]==M_DIG|M_GID and c["mask"][0]==0,"protected/held no promotion")
 try:prior_decisions([zz(10000,"train",1,100),zz(20000,"val",2,101)],prior,pm);raise AssertionError("cross-role accepted")
 except RuntimeError as e:req("cross-role"in str(e),"unexpected failure")
 pp=pr.copy();pp["key"]=np.frombuffer(k,dtype="V25");pp["row"]=7;pp["gid"]=12
 a=zz(20000,"train",1,100);rep,e=prior_decisions([a],{10000:pp,20000:pr},pm);req(a["mask"][0]==0 and len(rep)==1 and rep[0]["prior_index"]==7,"prospective lower prior replacement")
 a=zz(10000,"train",1,100);rep,e=prior_decisions([a],{10000:pr,20000:pp},pm);req(a["mask"][0]==M_PRIOR and not rep,"equal/higher prior wins")
 req(hit(np.array([dig(k)],dtype="<u8"),k)and not hit(np.array([dig(other)],dtype="<u8"),k),"protected digest membership")
 pp0=PROV.pack(2,7,100,200,34,M_GID|M_PREFIX);req(PROV.unpack(pp0)==(2,7,100,200,34,M_GID|M_PREFIX),"compact held provenance")

 # Synthetic natural fivefold draw: legal full standard history with claim witnesses.
 cyc=["g1f3","g8f6","f3g1","f6g8"]*4;plen=12;gid=999;seed=77;budget=10000
 b0,rep0,dup0=new_state(chess.Board());hh=[];events=[];search=[]
 for ply,u in enumerate(cyc):
  flags=claim_flags(b0,rep0,dup0,has_actual_legal_next=True)
  if flags:
   prefix=ply<plen
   events.append(dict(ply=ply,side="W"if b0.turn else"B",fen=b0.fen(),history_sha=histsha(chess.STARTING_FEN,hh),stage="PREFIX"if prefix else"SEARCH",witnesses=flags,decision="DEFER_TO_NATURAL",completed_score=None if prefix else 0,completed_depth=None if prefix else 1,aligned=None if prefix else True,nodes=None if prefix else budget))
  if ply>=plen:search.append(dict(uci=u,cp=0,nodes=budget,sel=False,protected_rejected=False,completed_depth=1,aligned=True))
  mv=b0.parse_uci(u);rep0,dup0=advance(b0,mv,rep0,dup0);hh.append(u)
 req(b0.outcome(claim_draw=False).termination.name=="FIVEFOLD_REPETITION","synthetic natural terminal")
 zz0={k:0 for k in FIELDS};zz0.update(gid=456,prefix=cyc[:plen],ply=plen)
 g=dict(schema="RAM72_CLAIMSAFE_LEDGER_V2",scope="QUARANTINE_ONLY",policy="NATURAL_TERMINAL_HOLD_DECISIVE_LOSER_CLAIM_V1",fixture=False,initial_fen=chess.STARTING_FEN,seed=seed,game_id=gid,budget=budget,prefix=cyc[:plen],prefix_source={k:zz0[k]for k in FIELDS},search=search,claims=events,result="1/2-1/2",termination="FIVEFOLD_REPETITION",eligibility="NATURAL_ELIGIBLE",native_nodes=budget*4,raw_candidate_count=0,admitted_candidate_count=0,final_fen=b0.fen(),final_history_sha=histsha(chess.STARTING_FEN,hh))
 att=dict(gid=gid,seed=seed,nodes=budget*4,reason="NATURAL_ELIGIBLE");fake=np.array([dig(other)],dtype="<u8")
 sel,c,_,_,_,sg=verify_trace(g,att,budget,dict(pool=[zz0],digest=fake),fake);req(not sel and c["NATURAL_ELIGIBLE"]==1 and sg==456,"natural-claim trace")
 forged=copy.deepcopy(g);forged["claims"].pop(0)
 try:verify_trace(forged,att,budget,dict(pool=[zz0],digest=fake),fake);raise AssertionError("missing claim accepted")
 except RuntimeError as e:req("claim missing/spurious"in str(e),"unexpected forged claim failure")
 print(json.dumps(dict(status="PURE_SYNTHETIC_PASS",tests=["independent canonical","exact 32-byte BTD","STM WDL","malformed nibble reject","higher budget duplicate","protected/held group no promotion","cross-role block","prior lower replacement","higher prior hold","protected digest","compact held provenance","natural fivefold and claim witness replay","forged missing claim rejected"],engine_queries=0,files_written=0)))
def main():
 p=argparse.ArgumentParser();sub=p.add_subparsers(dest="action",required=True);b=sub.add_parser("build")
 b.add_argument("--root",type=pathlib.Path,required=True);b.add_argument("--terminal",required=True);b.add_argument("--wave-index",required=True);b.add_argument("--known",required=True);b.add_argument("--known-receipt",required=True);b.add_argument("--contexts",required=True);b.add_argument("--hold-gids",action="append",default=[]);b.add_argument("--required-key",action="append",default=[]);b.add_argument("--prior",action="append",required=True);b.add_argument("--out",type=pathlib.Path,required=True)
 r=sub.add_parser("verify");r.add_argument("--manifest",required=True);r.add_argument("--proof",type=pathlib.Path,required=True);sub.add_parser("selftest");a=p.parse_args()
 if a.action=="build":build(a)
 elif a.action=="verify":reader(a)
 else:selftest()
if __name__=="__main__":main()
