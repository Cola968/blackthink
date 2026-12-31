"""Strict, engine-independent verifier/packer for FULL own selfplay game ledgers.
Input: one JSON object per game, standard start, verified opening prefix, per-ply
{uci,cp,nodes,sel} with score STM. No partial/adjudicated WDL admitted.
A separate P0 receipt must establish actual teacher identity and complete exclusions.
This verifies exact feature identities and legal history, not whether an engine truly
computed the reported label (engine/build/raw UCI receipt is separately mandatory).
"""
import argparse, collections, hashlib, json, os, re, sqlite3, struct, tempfile
from pathlib import Path
import chess
import numpy as np

REC = struct.Struct("<Q16shBBI")
HEX64 = re.compile(r"[0-9a-f]{64}")
DEPTHS = (10000, 20000)
MATERIAL = {chess.PAWN:1, chess.KNIGHT:3, chess.BISHOP:3, chess.ROOK:5, chess.QUEEN:9, chess.KING:0}
def sha(p):
    h = hashlib.sha256()
    with open(p,"rb") as f:
        for b in iter(lambda:f.read(1<<20),b""): h.update(b)
    return h.hexdigest()
def require(ok, why):
    if not ok: raise ValueError(why)
def packed(b):
    n = bytearray(16)
    for i, sq in enumerate(chess.scan_forward(b.occupied)):
        p=b.piece_at(sq)
        n[i//2] |= (p.piece_type-1 + (0 if p.color else 6)) << (4*(i%2))
    return struct.pack("<Q16s",b.occupied,bytes(n)) + bytes((int(not b.turn),))
def orbit(b):
    h=b.transform(chess.flip_horizontal)
    return min(packed(b),packed(h),packed(b.mirror()),packed(h.mirror()))
def board_from_key(k):
    require(len(k)==25 and k[24] in (0,1),"invalid exclusion key")
    occ=int.from_bytes(k[:8],"little")
    require(occ.bit_count()<=32,"invalid exclusion occupancy")
    b=chess.Board(None); b.turn=(k[24]==0)
    for i,sq in enumerate(chess.scan_forward(occ)):
        v=(k[8+i//2]>>(4*(i%2)))&15
        require(v<12,"invalid exclusion piece")
        b.set_piece_at(sq,chess.Piece(v%6+1,v<6))
    require(packed(b)==k,"noncanonical exclusion bytes")
    require(b.king(chess.WHITE) is not None and b.king(chess.BLACK) is not None,"missing exclusion king")
    return b
def phase(b):
    # Material phase proxy, not game ply; reject early opening even if material changed.
    nonpawn=sum(MATERIAL[p.piece_type] for p in b.piece_map().values() if p.piece_type!=chess.PAWN)
    if nonpawn<=12: return "end"
    if 13<=nonpawn<=32 and b.fullmove_number>=12: return "mid"
    # Complex closed middle games often retain all pieces, after ply >=32.
    if b.fullmove_number>=17: return "mid"
    return "opening"
def game_rows(g):
    budget=g["budget"]; gid=g["game_id"]; seed=g["seed"]
    require(type(budget) is int and budget in DEPTHS,"invalid budget")
    require(type(gid) is int and 0<=gid<2**32,"invalid game ID")
    require(type(seed) is int and seed>=0,"invalid seed")
    b=chess.Board(); opening=g["prefix"]
    require(isinstance(opening,list) and 8<=len(opening)<=20,"invalid own opening length")
    for x in opening:
        require(not b.is_game_over(claim_draw=False),"opening after terminal")
        b.push(b.parse_uci(x))
    moves=g["search"]; rows=[]; total_nodes=0; observed=collections.Counter()
    require(isinstance(moves,list) and 0<len(moves)<=400,"invalid search length")
    split="val" if int.from_bytes(hashlib.sha256(str(seed).encode()).digest()[:8],"big")%100==7 else "train"
    for ply,m in enumerate(moves):
        require(not b.is_game_over(claim_draw=False),"move after terminal")
        mv=b.parse_uci(m["uci"]); n=m["nodes"]; cp=m["cp"]
        require(type(n) is int and 0<n<=budget+max(64,budget//100),"invalid node count")
        total_nodes+=n
        require(cp is None or (type(cp) is int and -31999<=cp<=31999),"invalid score")
        ph=phase(b)
        if m["sel"] is True:
            require(cp is not None and abs(cp)<4000 and n>=budget and m.get("aligned") is True and type(m.get("completed_depth")) is int and m["completed_depth"]>0,"selected abbreviated/mate/excess/misaligned label")
            require(not b.is_check() and not b.is_capture(mv) and mv.promotion is None and b.halfmove_clock<80,"selected nonquiet position")
            require(ph in ("mid","end"),"selected opening")
            k=packed(b); rows.append((orbit(b), k, cp, int(not b.turn), ph, ply))
        elif m["sel"] is not False: raise ValueError("invalid selection flag")
        observed[ph]+=1
        b.push(mv)
    outcome=b.outcome(claim_draw=False)
    require(outcome is not None, "unfinished or adjudicated game")
    result=outcome.result(); require(result==g["result"],"game result mismatch")
    v=1 if outcome.winner is None else 2 if outcome.winner else 0
    return budget,gid,seed,split,[(o,k,REC.pack(int.from_bytes(k[:8],"little"),k[8:24],cp,v if stm==0 else 2-v,stm,gid),ph) for o,k,cp,stm,ph,p in rows],total_nodes,observed
def run(manifest_path, manifest_sha, out):
    require(sha(manifest_path)==manifest_sha,"manifest SHA mismatch")
    m=json.loads(Path(manifest_path).read_text()); root=Path(manifest_path).resolve().parent
    require(m["schema"]=="RAM72_G3_NIGHT_FULL_LEDGER_V1" and m["own_only"] is True,"invalid manifest")
    quarantine=m.get("quarantine_only") is True
    if quarantine:
        require(m.get("p0_pass") is False and m.get("quarantine_production_approved") is True and re.fullmatch(r"Sentinel_[0-9a-f]+",m.get("quarantine_owner_message","")),"separate quarantine approval missing")
    else:require(m["p0_pass"] is True,"P0 not established")
    for k in ("engine_sha256","network_sha256","p0_receipt_sha256","generator_sha256"):
        require(HEX64.fullmatch(m[k]),"missing hash "+k)
    require(m["network_sha256"].startswith("73fa6381fed50374"),"not frozen G3-E04")
    def checked(spec):
        p=(root/spec["path"]).resolve(); require(p.is_relative_to(root),"path escaped manifest root")
        require(sha(p)==spec["sha256"],"dependency SHA mismatch: "+spec["path"]); return p
    checked({"path":m["p0_receipt"],"sha256":m["p0_receipt_sha256"]})
    checked({"path":m["engine"],"sha256":m["engine_sha256"]})
    checked({"path":m["network"],"sha256":m["network_sha256"]})
    checked({"path":m["generator"],"sha256":m["generator_sha256"]})
    ex=checked(m["exclusion"]); logs=[checked(x) for x in m["ledgers"]]
    historical=checked(m["historical_digest_union"])
    require(historical.stat().st_size>0 and historical.stat().st_size%8==0,"invalid historical digest length")
    digests=np.memmap(historical,dtype="<u8",mode="r")
    require(bool(np.all(digests[1:]>digests[:-1])),"noncanonical historical digest order")
    require(len(logs)>0 and len(set(logs))==len(logs),"empty/duplicated ledger inventory")
    out=Path(out); require(not out.exists(),"output already exists")
    stats=collections.Counter(); phase_count=collections.Counter(); rates=collections.Counter(); node_count=collections.Counter()
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        tmp=Path(tmp); db=sqlite3.connect(tmp/"keys.sqlite"); db.execute("CREATE TABLE protected(k BLOB PRIMARY KEY) WITHOUT ROWID"); db.execute("CREATE TABLE seen(k BLOB PRIMARY KEY) WITHOUT ROWID"); db.execute("CREATE TABLE games(gid INTEGER PRIMARY KEY,seed TEXT UNIQUE)")
        for line in ex.open():
            k=bytes.fromhex(line.strip()); db.execute("INSERT OR IGNORE INTO protected VALUES (?)",(orbit(board_from_key(k)),))
        require(db.execute("SELECT COUNT(*) FROM protected").fetchone()[0]>0,"empty exclusion file")
        db.commit()
        handles={}
        try:
            for log in logs:
                for line in log.open():
                    g=json.loads(line); b,gid,seed,split,rows,n,ph=game_rows(g)
                    db.execute("INSERT INTO games VALUES (?,?)",(gid,str(seed))); rates[b]+=1; node_count[b]+=n
                    for k,v,r,phase_name in rows:
                        stats["candidates"]+=1
                        if db.execute("SELECT 1 FROM protected WHERE k=?",(k,)).fetchone(): stats["holdout_rejected"]+=1; continue
                        h=int.from_bytes(hashlib.sha256(k).digest()[:8],"little")
                        at=int(np.searchsorted(digests,np.uint64(h)))
                        if at<len(digests) and int(digests[at])==h: stats["historical_digest_rejected"]+=1; continue
                        x=db.execute("INSERT OR IGNORE INTO seen VALUES (?)",(k,))
                        if x.rowcount==0: stats["duplicates_rejected"]+=1; continue
                        name=f"{'QUARANTINE-' if quarantine else ''}{split}-n{b}-{phase_name}.btd"
                        if name not in handles: handles[name]=open(tmp/name,"wb")
                        handles[name].write(r); phase_count[name]+=1; stats["accepted"]+=1
                    db.commit()
        finally:
            for h in handles.values(): h.close()
            db.close()
        require(stats["accepted"]>0,"no admitted positions")
        require(set(rates)==set(DEPTHS),"missing budget")
        report=dict(schema="RAM72_NIGHT_AUDIT_V1",manifest_sha256=manifest_sha,rows=dict(stats),counts=dict(phase_count),games=dict(rates),native_nodes=dict(node_count),files={f.name:sha(f) for f in tmp.glob("*.btd")},scope=("QUARANTINE ONLY, NO TRAINING/DELIVERY AS CLEARED DATA; known exact and historical digest exclusions only, full holdout still unverified" if quarantine else "legal replay, exact symmetric feature exclusion/dedup plus historical digest union; full provenance/coverage separately verified by P0 receipt"))
        out.mkdir()
        for f in tmp.glob("*.btd"): os.replace(f,out/f.name)
        (out/"audit.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    return report
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("--manifest",required=True); p.add_argument("--manifest-sha256",required=True); p.add_argument("--out",required=True); a=p.parse_args()
    print(json.dumps(run(a.manifest,a.manifest_sha256,a.out),indent=2))
