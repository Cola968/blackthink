#!/usr/bin/env python3
"""AG05 streaming shard writer prototype. Synthetic proof only.
Two atomic directories per shard: frozen [games once + position references], then
completed [paired label arms]. No real-label or production contract accepted.
Filesystem backend and in-memory backend share exact validator. No deletes.
Actual new research requires separately reviewed worker/source/holdout receipts,
coordinator lease and safe storage; this prototype cannot start labels/training.
"""
import argparse,collections,hashlib,json,math,os,re,sys
from pathlib import Path
import chess
from quality_gate import network_key
MAX_ROWS=4096
MAX_GAME_ROWS=4
MIN_FLOOR=2*1024**3
STAGE_LIMIT=8*1024**2  # synthetic only, include frozen + complete bytes
CHUNK_LIMIT=4*1024**2
SHA_RE=re.compile(r"^[0-9a-f]{64}$")
def require(ok,msg):
    if not ok: raise ValueError(msg)
def canon(obj):return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def h(dat):return hashlib.sha256(dat).hexdigest()
def objsha(o):return h(canon(o))
def jl(rows):return b"".join(canon(v)+b"\n" for v in rows)
def unjl(blob):
    require(not blob or blob.endswith(b"\n"),"truncated jsonl")
    rs=[json.loads(line) for line in blob.splitlines()]
    require(jl(rs)==blob,"noncanonical/truncated jsonl")
    return rs
def doc(o):return canon(o)+b"\n"
def un_doc(blob):
    o=json.loads(blob);require(doc(o)==blob,"noncanonical/truncated receipt");return o
def safe_digest(s):return isinstance(s,str) and SHA_RE.fullmatch(s) is not None
def named(i):return f"shard-{i:06}"
def hash_manifest(files):return {k:{"sha256":h(v),"bytes":len(v)} for k,v in sorted(files.items())}
def stage_contract(holdouts,known,arms=(20000,80000)):
    """Synthetic contract emitted before any game/position/label. Immutable."""
    return dict(schema="AG05_STREAM_V1",scope="SYNTHETIC_PROOF_ONLY",namespace="FRESH-SYNTH-AG05",
        arms=list(arms),holdout_keys=sorted(holdouts),holdout_sha256=objsha(sorted(holdouts)),
        known_keys=sorted(known),known_sha256=objsha(sorted(known)),
        training_authorized=False,production_gate_approved=False,global_historical_clearance=False,
        historical_missing=["latest Claude actual full path replay","Kaggle external600/prior15 combined actual receipt",
                            "8 local sealed holdouts","global cross-cloud join"],
        teacher=dict(binary_sha256="a"*64,net_sha256="b"*64,profile_sha256="c"*64),
        stage_limit=STAGE_LIMIT,chunk_max_rows=MAX_ROWS)
def check_contract(c):
    require(c==stage_contract(c["holdout_keys"],c["known_keys"],tuple(c["arms"])),"contract changed or non-synthetic")
    require(c["arms"] in ([20000,80000],[20000,40000,80000]),"unsupported paired arms")
    for k in ("holdout_keys","known_keys"):
        require(all(safe_digest(x) for x in c[k]) and len(c[k])==len(set(c[k])),"bad exclusion keys")
    return c
class MemStore:
    """Atomic visibility, isolated synthetic backend; no real filesystem writes."""
    def __init__(self,total=30*1024**3,free=4*1024**3):
        self.items={};self.total=total;self.free=free;self.pending=set();self.contract=None
    def bind_contract(self,c):
        if self.contract is None:self.contract=doc(c)
        require(self.contract==doc(c),"changed prelabel stage contract")
    def ls(self,ns):
        require(not self.pending,"partial pending shard")
        return sorted(k[1] for k in self.items if k[0]==ns)
    def read(self,ns,name):return dict(self.items[(ns,name)])
    def disk(self):return self.total,self.free-sum(len(v) for f in self.items.values() for v in f.values())
    def atomic(self,ns,name,files):
        require(not self.pending and (ns,name) not in self.items,"partial or duplicate commit")
        self.items[(ns,name)]=dict(files)
class FileStore:
    """Real filesystem backend. Requires existing empty real namespace dirs.
    Does not create stage root automatically; never follows symlinks or deletes.
    Pending dirs are retained on errors and BLOCK resume instead of guessing."""
    def __init__(self,root):
        self.root=Path(root)
        require(self.root.exists() and self.root.is_dir() and not self.root.is_symlink(),"stage root missing/symlink")
        for ns in ("frozen","complete"):
            q=self.root/ns;require(q.is_dir() and not q.is_symlink(),"missing real namespace dir")
    def bind_contract(self,c):
        p=self.root/"contract.json"
        require(p.is_file() and not p.is_symlink() and p.read_bytes()==doc(c),"missing/mismatched preregistered synthetic contract")
    def ls(self,ns):
        p=self.root/ns;names=[]
        for q in p.iterdir():
            require(not q.is_symlink() and q.is_dir() and re.fullmatch(r"shard-[0-9]{6}",q.name),"partial/foreign shard directory")
            names.append(q.name)
        return sorted(names)
    def read(self,ns,name):
        require(re.fullmatch(r"shard-[0-9]{6}",name) is not None,"bad name")
        d=self.root/ns/name;require(d.is_dir() and not d.is_symlink(),"missing/symlink shard")
        result={};size=0
        for p in d.iterdir():
            require(p.is_file() and not p.is_symlink(),"nonregular shard member")
            size+=p.stat().st_size;require(size<=CHUNK_LIMIT,"shard file cap exceeded before read")
            result[p.name]=p.read_bytes()
        return result
    def disk(self):
        v=os.statvfs(self.root);return v.f_blocks*v.f_frsize,v.f_bavail*v.f_frsize
    def atomic(self,ns,name,files):
        require(re.fullmatch(r"shard-[0-9]{6}",name) is not None,"bad shard directory")
        d=self.root/ns; final=d/name; pending=d/(".pending-"+name)
        require(not final.exists() and not pending.exists(),"duplicate/partial shard")
        pending.mkdir()
        # If any error, leave pending evidence and stop.
        for k,b in sorted(files.items(),key=lambda x:x[0].endswith("receipt.json")):
            require(re.fullmatch(r"[a-z0-9_-]+[.][a-z]+",k) is not None,"invalid file name")
            p=pending/k
            with open(p,"xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
            require(p.read_bytes()==b,"byte readback failed")
        def sync_dir(p):
            fd=os.open(p,os.O_RDONLY)
            try:os.fsync(fd)
            finally:os.close(fd)
        sync_dir(pending)
        # single coordinator writer required. No overwrite if destination appears.
        require(not final.exists(),"destination appeared")
        # Linux atomic rename with RENAME_NOREPLACE; no empty-directory replacement race.
        import ctypes
        require(sys.platform.startswith("linux"),"atomic no-replace backend unavailable")
        libc=ctypes.CDLL(None,use_errno=True);fn=getattr(libc,"renameat2",None)
        require(fn is not None,"renameat2 unavailable; refuse non-atomic fallback")
        fn.argtypes=(ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint)
        fn.restype=ctypes.c_int
        if fn(-100,os.fsencode(pending),-100,os.fsencode(final),1)!=0:
            errno=ctypes.get_errno();raise OSError(errno,os.strerror(errno))
        sync_dir(d)
def write_preflight(store,files,used,contract):
    add=sum(len(v) for v in files.values())
    total,free=store.disk()
    floor=max(MIN_FLOOR,math.ceil(total*.1))
    require(add<=CHUNK_LIMIT and used+add<=contract["stage_limit"],"byte cap BLOCK")
    require(free>=floor+add,"low disk BLOCK")
    return add
def split_for(c,gid):
    return "validation" if hashlib.sha256((c["namespace"]+"-SPLIT:"+gid).encode()).digest()[0]<52 else "train"
def seal_game(gid,moves,source):
    """No label touches this game; source is synthetic fixture provenance."""
    return dict(game_id=gid,moves=moves,source_sha256=source)
def required_plies(positions):
    require(0<len(positions)<=MAX_ROWS,"invalid chunk length")
    asks=collections.defaultdict(set)
    for r in positions:
        require(type(r["ply"]) is int and r["ply"]>0,"invalid requested ply")
        asks[r["game_id"]].add(r["ply"])
    return asks
def validate_games(c,games,seen_games,asks):
    ids=set();boards={}
    require(0<len(games)<=len(asks)<=MAX_ROWS,"invalid game chunk")
    # In synthetic fixtures short legal histories are allowed; actual Fresh must enforce
    # full terminal games and all known/prior/path exclusion receipts separately.
    for game in games:
        require(set(game)=={"game_id","moves","source_sha256"},"unexpected game fields")
        gid=game["game_id"]
        require(type(gid) is str and gid.startswith(c["namespace"]+"-") and gid not in ids and gid not in seen_games,"duplicate/foreign game")
        require(safe_digest(game["source_sha256"]),"missing game source digest")
        moves=game["moves"]
        require(type(moves) is list and 0<len(moves)<=300,"invalid history length")
        b=chess.Board();states={}
        for i,u in enumerate(moves,1):
            m=chess.Move.from_uci(u)
            require(not b.is_game_over(claim_draw=False) and m in b.legal_moves,"illegal/unreachable full game history")
            b.push(m)
            key=network_key(b)
            require(key not in c["holdout_keys"],"whole-game holdout path overlap")
            # Store only lightweight exact state proofs, not Board copies.
            if i<len(moves) and i in asks[gid]:
                states[i]=(b.fen(en_passant="fen"),key,b.is_check(),b.is_game_over(claim_draw=False),b.is_repetition(3))
        require(b.is_game_over(claim_draw=False) or b.is_repetition(3) or b.is_fifty_moves(),"unfinished game")
        require(gid in asks and set(states)==asks[gid],"unreachable requested ply")
        ids.add(gid);boards[gid]=(game,states)
    return boards
def position(game,ply,board):
    """Canonical identity bound to full immutable game; history copied only once."""
    gid=game["game_id"]
    key=network_key(board);game_sha=objsha(game)
    rid=objsha({"game_sha256":game_sha,"ply":ply,"canonical_sha256":key})
    return dict(id=rid,game_id=gid,game_sha256=game_sha,ply=ply,
        history_sha256=objsha(game["moves"][:ply]),fen_sha256=h(board.fen(en_passant="fen").encode()),canonical_sha256=key)
def validate_positions(c,positions,boards,seen_ids,seen_keys):
    require(0<len(positions)<=MAX_ROWS,"invalid chunk length")
    gids=collections.defaultdict(list);ids=set();keys=set()
    for r in positions:
        require(set(r)=={"id","game_id","game_sha256","ply","history_sha256","fen_sha256","canonical_sha256","split"},"prelabel row schema/label contamination")
        gid=r["game_id"];ply=r["ply"]
        require(gid in boards and type(ply)is int and ply in boards[gid][1],"unbound game ply")
        game,states=boards[gid];fen,key,ischeck,terminal,rep3=states[ply]
        require(not ischeck and not terminal and not rep3,"invalid static position")
        require(key not in c["known_keys"] and key not in c["holdout_keys"],"known/holdout position overlap")
        require(r["canonical_sha256"]==key and r["game_sha256"]==objsha(game) and r["history_sha256"]==objsha(game["moves"][:ply])
                and r["fen_sha256"]==h(fen.encode()),"true-state/hash mismatch")
        rid=objsha({"game_sha256":r["game_sha256"],"ply":ply,"canonical_sha256":key})
        require(r["id"]==rid and rid not in ids and rid not in seen_ids and key not in keys and key not in seen_keys,"duplicate/mismatched row identity")
        require(r["split"]==split_for(c,gid),"deterministic split mismatch")
        require(len(gids[gid])<MAX_GAME_ROWS and all(abs(ply-p)>=12 for p in gids[gid]),"per-game cap or spacing")
        gids[gid].append(ply);ids.add(rid);keys.add(key)
    require(set(gids)==set(boards),"unreferenced complete game")
    return ids,keys
def label_rows(c,rows,boards,arms):
    require(set(arms)==set(map(str,c["arms"])),"missing or unexpected label arm")
    for depth in c["arms"]:
        arm=arms[str(depth)]
        require(len(arm)==len(rows),"paired length mismatch")
        for r,z in zip(rows,arm):
            require(set(z)=={"id","nodes","cp","bestmove","wdl","teacher"},"missing label fields")
            require(z["id"]==r["id"] and type(z["nodes"])is int and z["nodes"]==depth,"label ID or actual node mismatch")
            require(type(z["cp"])is int and abs(z["cp"])<31872 and type(z["wdl"])is int and z["wdl"]==255,"mate or WDL mismatch")
            require(z["teacher"]==c["teacher"],"teacher identity mismatch")
            fen=boards[r["game_id"]][1][r["ply"]][0];b=chess.Board(fen)
            require(chess.Move.from_uci(z["bestmove"]) in b.legal_moves,"illegal label bestmove")
    return True
class Writer:
    def __init__(self,store,contract):
        self.s=store;self.c=check_contract(contract)
        self.s.bind_contract(self.c)
        self.resume()
    def _freeze_read(self,i,seen_games,seen_ids,seen_keys):
        files=self.s.read("frozen",named(i))
        require(set(files)=={"games.jsonl","positions.jsonl","freeze-receipt.json"},"partial frozen shard")
        rc=un_doc(files["freeze-receipt.json"])
        body={k:v for k,v in files.items() if k!="freeze-receipt.json"}
        require(rc==dict(index=i,contract_sha256=objsha(self.c),files=hash_manifest(body),scope="SYNTHETIC_PRELABEL_FREEZE"),"freeze receipt mismatch")
        games=unjl(files["games.jsonl"]);rows=unjl(files["positions.jsonl"])
        boards=validate_games(self.c,games,seen_games,required_plies(rows));ids,keys=validate_positions(self.c,rows,boards,seen_ids,seen_keys)
        return files,rc,rows,boards,ids,keys
    def _complete_read(self,i,frc,rows,boards):
        files=self.s.read("complete",named(i));body={k:v for k,v in files.items() if k!="complete-receipt.json"}
        require("complete-receipt.json" in files,"partial complete receipt")
        require(set(body)=={f"labels-{d}.jsonl" for d in self.c["arms"]},"partial/missing label arms")
        rc=un_doc(files["complete-receipt.json"])
        require(rc==dict(index=i,freeze_receipt_sha256=objsha(frc),contract_sha256=objsha(self.c),files=hash_manifest(body),
            rows=len(rows),scope="SYNTHETIC_PAIRED_COMPLETE_NOT_RELEASE",training_authorized=False),"complete receipt mismatch")
        label_rows(self.c,rows,boards,{str(d):unjl(body[f"labels-{d}.jsonl"])for d in self.c["arms"]})
        return files
    def resume(self):
        fs=self.s.ls("frozen");cs=self.s.ls("complete")
        require(fs==[named(i)for i in range(len(fs))] and cs==[named(i)for i in range(len(cs))],"noncontiguous shard index")
        require(len(cs)<=len(fs)<=len(cs)+1,"unexpected completion sequence")
        seen_games=set();seen_ids=set();seen_keys=set();used=0;rows_n=0
        for i in range(len(fs)):
            f,rc,rows,boards,ids,keys=self._freeze_read(i,seen_games,seen_ids,seen_keys)
            seen_games.update(boards);seen_ids.update(ids);seen_keys.update(keys);used+=sum(len(v)for v in f.values());rows_n+=len(rows)
            if i<len(cs):used+=sum(len(v)for v in self._complete_read(i,rc,rows,boards).values())
        require(used<=self.c["stage_limit"],"stage byte cap exceeded")
        self.next=len(fs);self.complete=len(cs);self.used=used;self.games=seen_games;self.ids=seen_ids;self.keys=seen_keys
        return dict(status="WAITING_LABELS"if len(fs)>len(cs)else"READY_SYNTHETIC_ONLY",frozen=len(fs),complete=len(cs),rows=rows_n,bytes=used,training_authorized=False)
    def freeze(self,games,rows):
        self.resume();require(self.next==self.complete,"previous frozen shard incomplete")
        # No arms accepted yet. Bind holdout+known+split before labeling.
        boards=validate_games(self.c,games,self.games,required_plies(rows))
        validate_positions(self.c,rows,boards,self.ids,self.keys)
        i=self.next;f={"games.jsonl":jl(games),"positions.jsonl":jl(rows)}
        r=dict(index=i,contract_sha256=objsha(self.c),files=hash_manifest(f),scope="SYNTHETIC_PRELABEL_FREEZE")
        f["freeze-receipt.json"]=doc(r)
        write_preflight(self.s,f,self.used,self.c)
        self.s.atomic("frozen",named(i),f)
        self.resume()
        return objsha(r)
    def commit_labels(self,freeze_sha,arms):
        self.resume();require(self.next==self.complete+1,"no unique pending frozen shard")
        i=self.complete
        # resume already checked global uniqueness; inspect exact immutable frozen.
        f,rc,rows,boards,_,_=self._freeze_read(i,set(),set(),set())
        require(freeze_sha==objsha(rc),"wrong frozen contract receipt")
        label_rows(self.c,rows,boards,arms)
        body={f"labels-{d}.jsonl":jl(arms[str(d)])for d in self.c["arms"]}
        body["complete-receipt.json"]=doc(dict(index=i,freeze_receipt_sha256=objsha(rc),contract_sha256=objsha(self.c),files=hash_manifest(body),
            rows=len(rows),scope="SYNTHETIC_PAIRED_COMPLETE_NOT_RELEASE",training_authorized=False))
        write_preflight(self.s,body,self.used,self.c)
        self.s.atomic("complete",named(i),body)
        return self.resume()
def fixtures(c,n=1):
    # Synthetic short checkmate histories; no project data or actual teacher.
    histories=[["e2e4","e7e5","f1c4","b8c6","d1h5","g8f6","h5f7"],
               ["f2f3","e7e5","g2g4","d8h4"]]
    games=[];positions=[];arms={str(d):[] for d in c["arms"]}
    for i in range(n):
        moves=histories[i];gid=c["namespace"]+"-"+str(i);game=seal_game(gid,moves,"d"*64);games.append(game)
        b=chess.Board();ply=2
        for m in moves[:ply]:b.push_uci(m)
        r=position(game,ply,b);r["split"]=split_for(c,gid);positions.append(r)
        best=next(iter(b.legal_moves)).uci()
        for d in c["arms"]:arms[str(d)].append(dict(id=r["id"],nodes=d,cp=17,bestmove=best,wdl=255,teacher=c["teacher"]))
    return games,positions,arms
def selftest(real_root=None):
    from copy import deepcopy
    c=stage_contract([],[]);games,rows,arms=fixtures(c)
    store=MemStore();w=Writer(store,c);fr=w.freeze(games,rows)
    require(Writer(store,c).resume()["status"]=="WAITING_LABELS","resume incomplete freeze")
    require(Writer(store,c).commit_labels(fr,arms)["complete"]==1,"complete resume")
    # second independent valid shard, original games never copied again.
    all_g,all_r,all_a=fixtures(c,2);g2=all_g[1:];r2=all_r[1:];a2={k:v[1:]for k,v in all_a.items()}
    w=Writer(store,c);fr2=w.freeze(g2,r2);w.commit_labels(fr2,a2)
    require(Writer(store,c).resume()["rows"]==2,"two-shard resume")
    negatives=[]
    def reject(k,fn):
        try:fn()
        except (ValueError, KeyError, TypeError, json.JSONDecodeError):negatives.append(k);return
        raise RuntimeError("negative accepted "+k)
    reject("duplicate game",lambda:Writer(store,c).freeze(games,rows))
    gdup=seal_game(c["namespace"]+"-dup",games[0]["moves"],"e"*64);b=chess.Board()
    for u in gdup["moves"][:2]:b.push_uci(u)
    rdup=position(gdup,2,b);rdup["split"]=split_for(c,gdup["game_id"])
    reject("duplicate canonical in different game",lambda:Writer(store,c).freeze([gdup],[rdup]))
    t=MemStore();Writer(t,c);reject("stage contract mutation",lambda:Writer(t,stage_contract(["1"*64],[])))
    x=deepcopy(rows);x[0]["id"]="0"*64;reject("mismatched id",lambda:Writer(MemStore(),c).freeze(games,x))
    x=deepcopy(rows);x[0]["split"]="validation" if rows[0]["split"]=="train" else "train";reject("split mismatch",lambda:Writer(MemStore(),c).freeze(games,x))
    x=deepcopy(rows);x[0]["fen_sha256"]="0"*64;reject("state mismatch",lambda:Writer(MemStore(),c).freeze(games,x))
    c2=stage_contract([rows[0]["canonical_sha256"]],[]);reject("holdout overlap",lambda:Writer(MemStore(),c2).freeze(games,rows))
    c2=stage_contract([],[rows[0]["canonical_sha256"]]);reject("known overlap",lambda:Writer(MemStore(),c2).freeze(games,rows))
    st=MemStore();w=Writer(st,c);f=w.freeze(games,rows);reject("wrong freeze",lambda:w.commit_labels("0"*64,arms))
    z=deepcopy(arms);z["80000"][0]["id"]="0"*64;reject("mismatched label identity",lambda:w.commit_labels(f,z))
    z=deepcopy(arms);del z["80000"];reject("partial label pair",lambda:w.commit_labels(f,z))
    z=deepcopy(arms);z["80000"][0]["nodes"]=79999;reject("nonexact budget",lambda:w.commit_labels(f,z))
    reject("cannot skip pending labels",lambda:w.freeze(g2,r2))
    t=deepcopy(store);t.items[("complete","shard-000000")]["labels-80000.jsonl"]=b"{";reject("truncation",lambda:Writer(t,c))
    t=deepcopy(store);t.pending.add("partial");reject("partial pending shard",lambda:Writer(t,c))
    t=deepcopy(store);del t.items[("frozen","shard-000000")];reject("noncontiguous resume",lambda:Writer(t,c))
    t=MemStore(free=MIN_FLOOR-1);reject("low disk",lambda:Writer(t,c).freeze(games,rows))
    t=deepcopy(store);t.items[("frozen","shard-000001")]["games.jsonl"]=t.items[("frozen","shard-000000")]["games.jsonl"];reject("receipt or duplicated game corruption",lambda:Writer(t,c))
    c3=stage_contract([],[]);c3["training_authorized"]=True;reject("non-synthetic release flag",lambda:Writer(MemStore(),c3))
    # Actual filesystem test optional only in authorized explicitly staged empty root.
    if real_root is not None:
        fs=FileStore(real_root);require(not fs.ls("frozen") and not fs.ls("complete"),"real synthetic root not empty")
        fw=Writer(fs,c);receipt=fw.freeze(games,rows);Writer(fs,c).commit_labels(receipt,arms)
        require(Writer(fs,c).resume()["complete"]==1,"real backend resume")
    return dict(status="PASS",positive=3+(real_root is not None),negative=len(negatives),negatives=negatives,
        in_memory=True,actual_filesystem_test=real_root is not None,shadow_bytes=Writer(store,c).resume()["bytes"],
        training_authorized=False,generated_real_labels=False)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--selftest",action="store_true");p.add_argument("--synthetic-root",type=Path);p.add_argument("--print-synthetic-contract",action="store_true");a=p.parse_args()
    if a.print_synthetic_contract:
        require(not a.selftest and a.synthetic_root is None,"contract printing only")
        sys.stdout.buffer.write(doc(stage_contract([],[])));sys.exit(0)
    require(a.selftest,"only explicit synthetic selftest supported")
    print(json.dumps(selftest(a.synthetic_root),sort_keys=True))
