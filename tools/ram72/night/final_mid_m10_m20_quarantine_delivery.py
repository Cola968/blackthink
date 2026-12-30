"""Final immutable M10/M20 quarantine aggregate. NO engine, live DB, controller,
upload or training. Build only on root-authorized copied terminal and pinned
archive/context inventory; independent reader is a separate command.
"""
import argparse,collections,copy,hashlib,json,os,pathlib,random,re,shutil,struct,sys,time,zipfile
import chess,numpy as np
from verify_night_selfplay import orbit,packed,board_from_key,phase
from claim_core import new_state,advance,claim_flags
P0=4789270
PRIOR_PINS={"d062ea6263fdd777e332a37193b43926971d5286cefbb7190c3b4f4269145398","1941b5a763f9d1544f67a6e231a65852562fe314fe83f411b29c81d907f9b6ef"}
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
def v5_claim(storage,budget,source_gid,source_orbit):
 state=storage[budget]
 req(type(source_gid)is int and type(source_orbit)is str and len(source_orbit)==50,"V5 source identity schema")
 req(source_gid not in state["gid"] and source_orbit not in state["orbit"],"V5 repeated started source GID or orbit across pool rebind")
 state["gid"].add(source_gid);state["orbit"].add(source_orbit)
def new_v5_seen():return {b:{"gid":set(),"orbit":set()}for b in (10000,20000)}
def validate_v5(folder,r,ctx,wave):
 pp=folder/"source-plan.json";req(sha(pp)==r["plan_sha"]and sha(folder/"workers-started.json")==r["worker_start_receipt_sha"]and sha(folder/"workers-ended.json")==r["worker_end_receipt_sha"],"V5 plan/start/end hash")
 p=js(pp);s=js(folder/"workers-started.json");e=js(folder/"workers-ended.json")
 req(p["scope"]=="QUARANTINE_ONLY"and p["wave"]==wave and p["gate_sha"]==r["gate_sha256"]and p["binding"]==r["mid_binding"]and not e["launch_failed"]and e["all_worker_groups_empty"],"V5 completed plan")
 assignments={x["lane"]:x for x in p["assignments"]};ids={x["lane"]:x for x in s["workers"]};ends={x["lane"]:x for x in e["results"]}
 req(set(assignments)==set(ids)==set(ends)and len(assignments)==len(p["assignments"])==len(r["workers"]),"V5 lane inventory")
 sources=new_v5_seen()
 for lane,a in assignments.items():
  req(lane in(0,1,2)and a["budget"]in(10000,20000)and a["game_id_base"]==3500000000+wave*100000+lane*10000 and a["seed_base"]==202612300000000000+wave*100000+lane*10000,"V5 namespace")
  x,y=ids[lane],ends[lane];ip=folder/f"spawn-intent-{lane}.json";rp=folder/f"spawn-receipt-{lane}.json";i=js(ip);j=js(rp);ident=x["identity"]
  req(i==dict(lane=lane,plan_sha=r["plan_sha"],cmd=x["cmd"],start_new_session=True)and j==dict(lane=lane,plan_sha=r["plan_sha"],intent_sha=sha(ip),identity=ident)and x["intent_sha"]==sha(ip)and x["spawn_receipt_sha"]==sha(rp)and y["identity"]==ident and y["exit"]==0 and not y["group_survivors"]and ident["pid"]==ident["pgid"]and ident["start_ticks"]>0,"V5 process receipt")
  for q in a["sources"]:
   z=ctx["pool"][q["index"]];k=(q["gid"],q["orbit"]);req(k==(z["gid"],z["feature_orbit"]),"V5 reserved source identity");v5_claim(sources,a["budget"],k[0],k[1])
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
    q=tuple(starts[i]["source"]);v5_claim(v5_consumed,budget,q[0],q[1])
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
 req(len(meta)==16 and set(pins.values())==PRIOR_PINS and len(pins)==2,"expected exact pinned prior V1+V2 16 BTD cells")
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
def terminal_check(state,ts,proof,entries):
 req(state["status"]in("DEADLINE_COMPLETE","POOL_EXHAUSTED_COMPLETE","BOUNDARY_STOP_COMPLETE")and state["controller"]=="CLAIMSAFE_V2"and state["next_wave"]>=FIRST,"terminal state required")
 req(isinstance(entries,list)and [x["wave"]for x in entries]==list(range(FIRST,state["next_wave"]))and bool(entries),"noncontiguous/incomplete frozen wave inventory")
 last=entries[-1];req(proof["status"]=="ROOT_PINNED_MID_CLEAN_TERMINAL_NO_TRAINING"and proof["terminal_sha256"]==ts and proof["next_wave"]==state["next_wave"]and proof["last_verified_wave"]==last["wave"]and proof["last_verified_receipt_sha"]==last["receipt_sha"]and proof["controller_exit_verified"]is True and proof["no_active_workers"]is True and proof["all_completed_waves_archived"]is True,"missing/invalid external root terminal proof")
 variant=state.get("variant","RAM72_MID_V1")
 req(variant in("RAM72_MID_V1","RAM72_MID_V5_NOREUSE"),"unknown terminal variant")
 if variant=="RAM72_MID_V5_NOREUSE":
  req(state.get("no_active_workers")is True and state.get("last_wave")==last["wave"]and state.get("receipt_sha256")==last["receipt_sha"],"V5 terminal must explicitly prove no active workers, last wave and receipt")
 else:
  req(state["status"]=="DEADLINE_COMPLETE"and state.get("no_active_workers",True)is True,"legacy clean terminal")
  if "last_wave"in state:req(state["last_wave"]==last["wave"],"legacy last wave mismatch")
  if "receipt_sha256"in state:req(state["receipt_sha256"]==last["receipt_sha"],"legacy last receipt mismatch")
 return variant
def exact_inventory(expected,actual,tag):
 req(expected==actual,"missing/extra/reordered "+tag+" inventory")
def load_inputs(a):
 term,th=argspec(a.terminal);state=js(term);tp,tph=argspec(a.terminal_proof);proof=js(tp)
 wi,wh=argspec(a.wave_index);entries=js(wi);terminal_check(state,th,proof,entries)
 kp,kh=argspec(a.known);kr,khr=argspec(a.known_receipt);rec=js(kr);req(rec["status"]in("KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING","V2_SUPPLEMENTAL_KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING"),"known scope")
 req(rec.get("union_sha",rec.get("new_union_sha"))==kh,"known union receipt SHA");known=sorted_dig(kp);req(len(known)==rec.get("union_rows",rec.get("new_union_digests")),"known union rows")
 hp,hh=argspec(a.hold_gid_inventory);hi=js(hp)
 req(hi["status"]=="ROOT_PINNED_COMPLETE_KNOWN_WHOLE_GID_INVENTORY_NO_TRAINING"and hi["complete_known_scope"]is True and hi["known_union_sha"]==kh and hi["source_count"]==len(hi["sources"])and hi["source_count"]>0 and isinstance(hi["required_key_sources"],list)and bool(hi["limitations"]),"explicit complete known whole-GID root inventory required")
 held=set();pins={}
 for arg in hi["sources"]:
  p,h=argspec(arg);req(str(p)not in pins,"duplicated held source");pins[str(p)]=h
  gids=[int(x)for x in p.read_text().splitlines()];req(all(0<=g<2**32 for g in gids)and len(gids)==len(set(gids)),"numeric whole hold scope");held.update(gids)
 req(bool(held),"whole held GID inventory required")
 reqkeys=dict(rec.get("extra_orbit_sources",{}))
 for z in rec.get("source_key_counts",[]):reqkeys[z["path"]]={"sha256":z["sha256"]}
 for arg in hi["required_key_sources"]:
  p,h=argspec(arg);reqkeys[str(p)]={"sha256":h}
 for name,x in reqkeys.items():
  p=pathlib.Path(name);req(sha(p)==x["sha256"],"known exact source SHA")
  kk={bytes.fromhex(l.strip())for l in p.open()};req(kk and all(len(k)==25 for k in kk),"known exact source key");subset(known,np.unique(digs(kk)))
 cp,ch=argspec(a.contexts);ctx=load_contexts(cp,known,a.root.resolve())
 return state,entries,known,held,ctx,dict(terminal=a.terminal,terminal_proof=a.terminal_proof,wave_index=a.wave_index,known=a.known,known_receipt=a.known_receipt,hold_gid_inventory=a.hold_gid_inventory,contexts=a.contexts,prior=a.prior,root=str(a.root.resolve()))
def build(a):
 t=time.monotonic();state,entries,known,held,contexts,inputs=load_inputs(a);req(not a.out.exists(),"output exists")
 prior,pm,pins=prior_inventory(a.prior)
 # All prior 4,546,536 rows inventoried, including val and end.
 req(sum(len(x)for x in prior.values())==4546536,"prior immutable snapshot size")
 total_expected=sum(state["totals"].values())-P0;req(total_expected>0,"empty production scope")
 req(shutil.disk_usage(a.out.parent).free>=3*1024**3+max(64*1024**2,total_expected*60),"3GiB hard reserve + prospective derivative")
 files=[];wr=[];gids=set();seeds=set();v5used=new_v5_seen();bc=collections.Counter()
 for e in entries:
  folder=a.root.resolve()/"runs"/f"wave-{e['wave']:03d}"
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
def reader_match(z,index,record,key,gid,sg,ply,prefix_hold,held,known):
 req(index<len(z["raw"])and z["raw"][index].tobytes()==record and z["keys"][index].tobytes()==key and int(z["gid"][index])==gid,"independent selected board/BTD identity")
 req(0<=sg<2**32 and 12<=ply<=420,"reader source identity")
 z["source_gid"][index]=sg;z["ply"][index]=ply
 z["mask"][index]=(M_END if z["meta"]["phase"]!="mid"else 0)|(M_DIG if hit(known,key)else 0)|(M_GID if gid in held or sg in held else 0)|(M_PREFIX if prefix_hold else 0)
def check_disposition(z,j,sid,ix,gid,src,ply,mask):
 req(sid==z["meta"]["id"]and ix==j and gid==int(z["gid"][j])and src==int(z["source_gid"][j])and ply==int(z["ply"][j]),"independent exact source board/ply provenance")
 req(type(mask)is int and 0<=mask<64,"invalid disposition mask")
def reader(a):
 from types import SimpleNamespace
 from verify_claimsafe import verify as legacy_legal_verify
 p,h=argspec(a.manifest);o=p.parent;m=js(p);req(m["status"]=="MID_FINAL_KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING","manifest scope")
 inp=m["inputs"];root=pathlib.Path(inp["root"])
 i=SimpleNamespace(**dict(inp,root=root));state,entries,known,held,contexts,_=load_inputs(i)
 req(m["terminal_next_wave"]==state["next_wave"]and m["input_rows"]==sum(state["totals"].values())-P0 and m["known_digest_rows"]==len(known)and m["held_gid_count"]==len(held),"reader terminal/input totals")
 exact_inventory([e["wave"]for e in entries],[w["wave"]for w in m["wave_proofs"]],"wave proof")
 req(sha(o/"source-dispositions.bin")==m["source_dispositions_sha"]and sha(o/"prior-lower-budget-removals.jsonl")==m["prior_removals_sha"]and sha(o/"retained-feature-orbits.bin")==m["retained_keys_sha"],"derivative provenance SHA")
 # Independent packed row encoder: expand 64 squares, transform, repack.
 prior,pm,pins=prior_inventory(i.prior,ind=True);req(pm==m["prior_files"]and pins==m["prior_input_pins"],"prior inventory changed")
 files=[];source_meta=[];seen_gids=set();seen_seeds=set();used_plies=set();v5used=new_v5_seen();bc=collections.Counter();wave_prefix_holds={};wave_gid_holds={};reader_legal_plies=0;reader_natural_games=0;reader_worker_count=0;archives=[]
 for entry,w in zip(entries,m["wave_proofs"]):
  wave=entry["wave"];folder=root/"runs"/f"wave-{wave:03d}";r=js(folder/"verified/verified.json")
  req(r["schema"] in(V4_SCHEMA,V5_SCHEMA)and r["status"]=="VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY","reader wave scope")
  ctx=context_for(r,contexts);v5=r["schema"]==V5_SCHEMA;av=check_archive(folder,entry,r);archives.append(av)
  req(w["archive"]==av and w["schema"]==r["schema"]and w["budget_counts"]==r["budgets"]and w["phase_counts"]==r["counts"]and w["policy_counts"]==r["policy_counts"],"reader pinned wave proof metadata")
  assignments,ids=validate_v5(folder,r,ctx,wave)if v5 else ({},{})
  byname={};pos=collections.Counter();wcwave=collections.Counter();actual_workers=[];prefix_holds=set();gid_holds=set();accepted=collections.Counter();native=0;legalp=0
  req(set(r["counts"])==set(r["files"]),"reader original wave file inventory")
  for name,z in sorted(r["files"].items()):
   role,budget,ph=meta_name(name);q=folder/"verified"/name;raw=rows(q);req(sha(q)==z["sha256"]and len(raw)==z["rows"]==r["counts"][name],"reader original source SHA/count")
   sid=len(files);req(sid<65536,"source file id")
   fm=dict(id=sid,wave=wave,path=str(q),name=name,sha256=z["sha256"],rows=len(raw),role=role,budget=budget,phase=ph)
   n=len(raw);keys=canon_independent(raw).view("V25").ravel().copy()
   z0=dict(meta=fm,raw=raw,keys=keys,gid=gidraw(raw),source_gid=np.zeros(n,dtype="<u4"),ply=np.zeros(n,dtype="<u2"),mask=np.zeros(n,dtype="u1"))
   files.append(z0);source_meta.append(fm);byname[name]=z0
  req(len(r["workers"])==(len(assignments)if v5 else 3),"reader worker inventory count")
  exact_inventory([x["path"]for x in r["workers"]],[x["worker"]for x in w["raw_workers"]],"raw worker")
  for j,wr in enumerate(r["workers"]):
   lane=int(wr["path"].split("-")[-1]);req(wr["path"]==f"worker-{lane}"and (v5 or lane==j),"reader worker lane/order")
   q=folder/wr["path"];wp=q/"receipt.json";x=js(wp);led=q/"all-trajectories.jsonl";ap=q/"attempts.jsonl"
   req(sha(wp)==wr["receipt_sha256"]and sha(led)==x["ledger_sha256"]and sha(ap)==x["attempts_sha256"]and x["gate_sha256"]==r["gate_sha256"]and x["mid_binding"]==r["mid_binding"]and x["sources"]==r["sources"]and x["scope"]=="QUARANTINE_ONLY","reader worker receipt/source hashes")
   schema="RAM72_CLAIMSAFE_WORKER_MIDV5"if v5 else"RAM72_CLAIMSAFE_WORKER_V2";st="PRODUCED_CLAIMSAFE_MIDV5"if v5 else"PRODUCED_CLAIMSAFE_V2"
   req(x["schema"]==schema and x["status"]==st and x["source_sha256"]==r["mid_binding"]["variant_sources"]["produce_mid_v5.py"if v5 else"produce_mid.py"],"reader worker schema/source")
   budget=wr["budget"];gid0=3500000000+wave*100000+lane*10000;seed0=202612300000000000+wave*100000+lane*10000
   req(x["budget"]==budget and budget in (10000,20000)and x["game_id_base"]==gid0 and x["seed_base"]==seed0 and(v5 or budget==(10000 if lane<2 else 20000)),"reader worker namespace")
   attempts=[json.loads(l)for l in ap.open()];req(len(attempts)==x["attempts"]and sum(z["nodes"]for z in attempts)==x["native_nodes"]==wr["nodes"],"reader attempt/node totals");native+=x["native_nodes"]
   starts=None;ass=None
   if v5:
    ass=assignments[lane];sp=q/"starts.jsonl";req(sha(sp)==x["starts_sha256"]and x["plan_sha"]==r["plan_sha"]and x["lane"]==lane and x["engine_context_closed"]is True and x["engine_returncode"]==0 and x["engine_pgid"]==ids[lane]["identity"]["pgid"]and x["engine_start_ticks"]>0 and ass["budget"]==budget,"reader V5 worker completion");starts=[json.loads(l)for l in sp.open()]
    req(len(starts)==len(attempts)<=len(ass["sources"])and wr["attempts"]==len(attempts)and wr["reserved"]==len(ass["sources"])and wr["unstarted"]==len(ass["sources"])-len(attempts),"reader V5 reservations")
   for k,a0 in enumerate(attempts):
    gid=a0["gid"];seed=a0["seed"];req(gid==gid0+k and seed==seed0+k and gid not in seen_gids and seed not in seen_seeds and a0["reason"]in("NATURAL_ELIGIBLE","HELD_AMBIGUOUS","UNRESOLVED_REJECT"),"reader global attempt GID/seed")
    seen_gids.add(gid);seen_seeds.add(seed)
    if v5:
     req(a0["index"]==k and a0["plan_sha"]==r["plan_sha"]and set(a0)==set(starts[k])|{"nodes","reason"},"reader V5 attempt schema")
     sg,so=starts[k]["source"];v5_claim(v5used,budget,sg,so)
   wcounts=collections.Counter();before=sum(pos.values());nlines=0
   with led.open()as f:
    for k,line in enumerate(f):
     req(k<len(attempts),"reader extra raw trajectory");g=json.loads(line);a0=attempts[k];gid=g["game_id"];seed=g["seed"]
     req(gid==a0["gid"]and seed==a0["seed"]and g["budget"]==budget and g["native_nodes"]==a0["nodes"]and g["eligibility"]==a0["reason"]and g["fixture"]is False and 12<=len(g["prefix"])<=20,"reader raw attempt binding")
     src=expected_prefix(g,a0,ctx,ass,starts);sg=int(src["gid"])
     # Independently validate every mandatory/optional claim and natural outcome
     # using original python-chess legal verifier; then reconstruct exact board
     # sequence independently from builder's claim_core/packed encoder.
     vv=legacy_legal_verify(g,scope="QUARANTINE_ONLY");status=vv["status"];wcounts[status]+=1;reader_natural_games+=status=="NATURAL_ELIGIBLE"
     board=chess.Board();pre=False
     for u in g["prefix"]:
      req(board.outcome(claim_draw=False)is None,"reader prefix terminal");board.push(board.parse_uci(u))
      if board.ply()>=12:
       key=orbit(board);req(not hit(ctx["digest"],key),"reader old protected prefix");pre|=hit(known,key)
     if pre:prefix_holds.add(gid)
     if gid in held or sg in held:gid_holds.add(gid)
     rng=random.Random(seed^0x9E3779B97F4A7C15);plen=len(g["prefix"])
     split="val"if int.from_bytes(hashlib.sha256(str(seed).encode()).digest()[:8],"big")%100==7 else"train"
     result=g["result"];native_trace=0;raw_count=0
     for ply,x0 in enumerate(g["search"],plen):
      req(board.outcome(claim_draw=False)is None,"reader after natural terminal");mv=board.parse_uci(x0["uci"]);req(mv in board.legal_moves,"reader illegal move")
      cp=x0["cp"];n=x0["nodes"];dep=x0["completed_depth"];aligned=x0["aligned"];native_trace+=n;wcounts["misaligned"]+=not aligned
      ph=phase(board);quiet=not board.is_check()and not board.is_capture(mv)and not mv.promotion and board.halfmove_clock<80
      expected=(quiet and aligned and dep>0 and cp is not None and abs(cp)<4000 and n>=budget and ph in("mid","end")and(ph=="end"or rng.random()<.55)and(abs(cp)<=1000 or rng.random()<.3))
      req(bool(expected)==(x0["sel"]or x0["protected_rejected"])and not(x0["sel"]and x0["protected_rejected"]),"reader selection RNG")
      if expected:
       key=orbit(board);req(hit(ctx["digest"],key)==x0["protected_rejected"],"reader original protection")
       if x0["protected_rejected"]:wcounts["protected_rejected"]+=1
       else:
        raw_count+=1
        if status=="NATURAL_ELIGIBLE":
         # Independent board, 25-byte packed identity, exact CP and natural
         # WDL perspective. Match the first eligible published subsequence in
         # original per-file/worker order, not same-score/same-side guesses.
         key_raw=packed(board);stm=key_raw[24];v0={"1-0":2,"1/2-1/2":1,"0-1":0}[result]
         rec=key_raw[:24]+struct.pack("<hBBI",cp,v0 if stm==0 else 2-v0,stm,gid)
         name=f"QUARANTINE-{split}-n{budget}-{ph}.btd";z=byname.get(name);ix=pos[name]
         if z is not None and ix<len(z["raw"])and z["raw"][ix].tobytes()==rec:
          req((gid,ply)not in used_plies,"reader duplicate source disposition");used_plies.add((gid,ply))
          reader_match(z,ix,rec,key,gid,sg,ply,pre,held,known);pos[name]+=1
      board.push(mv)
     req(board.fen()==g["final_fen"]and native_trace==g["native_nodes"]and raw_count==g["raw_candidate_count"]==vv["raw_candidates"],"reader independent final/source label counts")
     wcounts["raw_candidates"]+=raw_count;wcounts["admitted_candidates"]+=vv["admitted_candidates"]
     nlines+=1;legalp+=len(g["prefix"])+len(g["search"])
   req(nlines==len(attempts)and dict(+wcounts)=={k:n for k,n in x["counts"].items()if n}=={k:n for k,n in wr["counts"].items()if n},"reader raw worker scope/counters")
   pub=sum(pos.values())-before;req(pub==wr["accepted"],"reader original worker published coverage")
   if v5:req(wr["source_gids"]==[z["source"][0]for z in starts],"reader V5 source GID set")
   accepted[budget]+=pub;wcwave.update(wcounts);reader_worker_count+=1
   actual_workers.append(dict(worker=wr["path"],receipt_sha=sha(wp),ledger_sha=sha(led),attempts_sha=sha(ap),attempts=len(attempts),published=pub))
  exact_inventory(actual_workers,w["raw_workers"],"raw worker metadata")
  req(all(pos[n]==z["meta"]["rows"]for n,z in byname.items()),"reader unmatched published source row")
  wcwave["dedup"]=r["dedup"];req(dict(+wcwave)=={k:n for k,n in r["policy_counts"].items()if n}and accepted==collections.Counter({int(k):v for k,v in r["budgets"].items()})and sum(pos.values())==wcwave["admitted_candidates"]-r["dedup"]and native==w["native_nodes"]and legalp==w["legal_plies"],"reader original wave/source conservation")
  req(sorted(prefix_holds)==w["prefix_new_held_generated_gids"]and sorted(gid_holds)==w["whole_held_generated_gids"],"reader whole-game hold scope")
  bc.update(accepted);reader_legal_plies+=legalp
  print("independent wave",wave,"rows",sum(pos.values()),flush=True)
 fields=("id","wave","path","name","sha256","rows","role","budget","phase")
 exact_inventory(source_meta,[{k:z[k]for k in fields}for z in m["source_files"]],"published source files")
 req(sum(z["rows"]for z in source_meta)==m["input_rows"]==len(used_plies) and bc==collections.Counter({10000:state["totals"]["10000"]-3050335,20000:state["totals"]["20000"]-1738935}),"reader complete terminal/cell totals")
 # Independently reconstructed records, not manifest-trusted CP-only map.
 rep,unexpected=prior_decisions(files,prior,pm)
 expectedrep=[json.loads(l)for l in(o/"prior-lower-budget-removals.jsonl").open()];req(rep==expectedrep and unexpected==m["prior_exact_overlap_events"],"reader prior cross-dedup mismatch")
 streams={n:(o/n).open("rb")for n in m["output_files"]};kk=[];counts=collections.Counter();cells=collections.defaultdict(collections.Counter);wavecells=collections.defaultdict(collections.Counter)
 prov=o/"source-dispositions.bin";req(prov.stat().st_size==PROV.size*m["input_rows"],"reader disposition length")
 try:
  with prov.open("rb")as f:
   for z,sm in zip(files,m["source_files"]):
    n=len(z["raw"]);actual=np.zeros(n,dtype="u1")
    for j in range(n):
     b=f.read(PROV.size);req(len(b)==PROV.size,"truncated disposition");sid,ix,gid,sg,ply,mask=PROV.unpack(b);check_disposition(z,j,sid,ix,gid,sg,ply,mask);actual[j]=mask
    req(np.array_equal(z["mask"],actual),"reader independent disposition mismatch")
    c=collections.Counter(map(int,actual));counts.update(c);keep=actual==0
    req(dict(c)=={int(k):v for k,v in sm["exclusive_masks"].items()}and int(keep.sum())==sm["retained"],"reader per-file disposition counts")
    fm=z["meta"];cell=f"{fm['role']}/{fm['budget']}/{fm['phase']}";cells[cell].update(c);wavecells[str(fm["wave"])+"/"+cell].update(c)
    if np.any(keep):
     name=fm["name"];req(name in streams and fm["phase"]=="mid","reader role/phase leakage");b=z["raw"][keep].tobytes();req(streams[name].read(len(b))==b,"reader retained byte sequence mismatch");kk.append(z["keys"][keep].copy())
   req(f.read(1)==b"","extra disposition data")
  expected_outputs={f"QUARANTINE-{role}-n{budget}-mid.btd"for role in("train","val")for budget in(10000,20000)}
  req(set(streams)==expected_outputs,"reader unknown/missing output cell")
  for name,f in streams.items():
   x=m["output_files"][name];req(f.read(1)==b""and sha(o/name)==x["sha256"]and (o/name).stat().st_size==x["bytes"]==x["rows"]*32,"reader output count/SHA")
 finally:
  for f in streams.values():f.close()
 keys=np.sort(np.concatenate(kk))if kk else np.empty(0,dtype="V25")
 req(len(keys)==m["retained_rows"]==counts[0] and len(np.unique(keys))==len(keys)and keys.tobytes()==(o/"retained-feature-orbits.bin").read_bytes()and dict(counts)=={int(k):v for k,v in m["exclusive_masks"].items()}and sum(counts.values())==m["input_rows"]and m["held_rows"]==m["input_rows"]-len(keys),"reader aggregate mismatch")
 req({k:dict(v)for k,v in cells.items()}=={k:{int(mask):n for mask,n in v.items()}for k,v in m["by_cell"].items()}and {k:dict(v)for k,v in wavecells.items()}=={k:{int(mask):n for mask,n in v.items()}for k,v in m["by_wave_cell"].items()},"reader per-cell/per-wave totals mismatch")
 proof=dict(status="INDEPENDENT_MID_QUARANTINE_VERIFIED_NO_TRAINING",manifest_sha=h,input_rows=sum(counts.values()),retained_rows=len(keys),held_rows=sum(counts.values())-len(keys),zero_final_known_or_whole_gid_or_prefix_hold_overlap=True,zero_unresolved_cross_prior_after_required_sidecar=True,prior_replacements_required=len(rep),retained_keys_sha=m["retained_keys_sha"],verified_waves=len(entries),verified_worker_receipts=reader_worker_count,verified_source_files=len(files),verified_archive_sha_count=len(archives),legal_plies=reader_legal_plies,natural_games=reader_natural_games,exact_independent_source_dispositions=len(used_plies),terminal_proof_sha=inp["terminal_proof"].rsplit("::",1)[1],held_gid_inventory_sha=inp["hold_gid_inventory"].rsplit("::",1)[1])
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

 # Reader must reject a same-CP/same-side fabricated ply, even if duplicate
 # board/label exists later. The first matched legal source subsequence sets ply.
 zzr=dict(meta=dict(id=7,phase="mid"),raw=x,keys=canon_independent(x).view("V25").ravel().copy(),gid=gidraw(x),source_gid=np.zeros(1,dtype="<u4"),ply=np.zeros(1,dtype="<u2"),mask=np.zeros(1,dtype="u1"))
 reader_match(zzr,0,r,k,1234,222,24,False,set(),np.array([dig(other)],dtype="<u8"));check_disposition(zzr,0,7,0,1234,222,24,0)
 def rejected(fn,word):
  try:fn();raise AssertionError("forgery accepted "+word)
  except RuntimeError as err:req(word in str(err),"wrong failure "+str(err))
 rejected(lambda:check_disposition(zzr,0,7,0,1234,222,26,0),"source board/ply")
 b2=b.copy();b2.push(next(iter(b2.legal_moves)));b2.push(next(iter(b2.legal_moves)));r2=row_bytes(b2,135,"1-0",1234)
 rejected(lambda:reader_match(zzr,0,r2,orbit(b2),1234,222,24,False,set(),np.array([dig(other)],dtype="<u8")),"board/BTD identity")
 rejected(lambda:exact_inventory([206,207],[206],"wave proof"),"missing/extra/reordered")
 rejected(lambda:exact_inventory([{"id":0},{"id":1}],[{"id":0}],"published source files"),"missing/extra/reordered")
 ts="a"*64;rs="b"*64;we=[dict(wave=206,receipt_sha=rs)];proof=dict(status="ROOT_PINNED_MID_CLEAN_TERMINAL_NO_TRAINING",terminal_sha256=ts,next_wave=207,last_verified_wave=206,last_verified_receipt_sha=rs,controller_exit_verified=True,no_active_workers=True,all_completed_waves_archived=True)
 state=dict(status="DEADLINE_COMPLETE",controller="CLAIMSAFE_V2",variant="RAM72_MID_V5_NOREUSE",next_wave=207,last_wave=206,receipt_sha256=rs)
 rejected(lambda:terminal_check(state,ts,proof,we),"V5 terminal")
 state["no_active_workers"]=True;req(terminal_check(state,ts,proof,we)=="RAM72_MID_V5_NOREUSE","valid V5 terminal")
 pbad=dict(proof,no_active_workers=False);rejected(lambda:terminal_check(state,ts,pbad,we),"external root terminal proof")
 vvseen=new_v5_seen();v5_claim(vvseen,10000,42,k.hex())
 rejected(lambda:v5_claim(vvseen,10000,42,other.hex()),"GID or orbit")
 rejected(lambda:v5_claim(vvseen,10000,43,k.hex()),"GID or orbit")
 v5_claim(vvseen,20000,42,k.hex())
 print(json.dumps(dict(status="PURE_SYNTHETIC_PASS",tests=["independent canonical","exact 32-byte BTD","STM WDL","malformed nibble reject","higher budget duplicate","protected/held group no promotion","cross-role block","prior lower replacement","higher prior hold","protected digest","compact held provenance","natural fivefold and claim witness replay","forged missing claim rejected","same-CP same-side forged ply rejected","same-CP wrong board rejected","missing wave inventory rejected","missing source inventory rejected","missing explicit V5 terminal rejected","valid V5 clean terminal","false external terminal proof rejected","V5 duplicated GID rejected","V5 duplicated orbit rejected"],engine_queries=0,files_written=0)))
def main():
 p=argparse.ArgumentParser();sub=p.add_subparsers(dest="action",required=True);b=sub.add_parser("build")
 b.add_argument("--root",type=pathlib.Path,required=True);b.add_argument("--terminal",required=True);b.add_argument("--terminal-proof",required=True);b.add_argument("--wave-index",required=True);b.add_argument("--known",required=True);b.add_argument("--known-receipt",required=True);b.add_argument("--contexts",required=True);b.add_argument("--hold-gid-inventory",required=True);b.add_argument("--prior",action="append",required=True);b.add_argument("--out",type=pathlib.Path,required=True)
 r=sub.add_parser("verify");r.add_argument("--manifest",required=True);r.add_argument("--proof",type=pathlib.Path,required=True);sub.add_parser("selftest");a=p.parse_args()
 if a.action=="build":build(a)
 elif a.action=="verify":reader(a)
 else:selftest()
if __name__=="__main__":main()
