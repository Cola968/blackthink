#!/usr/bin/env python3
"""Bounded grouped-Lichess CC0 pilot; quarantine by default. No downloader."""
import argparse, collections, hashlib, json, os, pathlib, sqlite3, struct
import chess
P = pathlib.Path
RECORD = struct.Struct("<Q16shBBI")
PACKER_REF = "39f631be163c849088ffe4aa9b77fdf59b7fd0fe"
PACKER_BLOB = "4b7cab65af438ae216b6ee8bb08f73d24c80bdd6"
SOURCE = "https://database.lichess.org/#evals"
ROLES = {"own_train", "own_validation", "protected", "prior_external"}
def sha(p):
    h = hashlib.sha256()
    with open(p,"rb") as f:
        for b in iter(lambda:f.read(1<<20),b""): h.update(b)
    return h.hexdigest()
def canon(x): return json.dumps(x, sort_keys=True, separators=(",",":"))
def pack(b, cp, index):
    # Independent reference implementation of pinned Blackthink pack_board.
    n=bytearray(16); pieces=sorted(b.piece_map().items())
    if not 2 <= len(pieces) <= 32 or not -32768 <= cp <= 32767: raise ValueError("range")
    for i,(_,p) in enumerate(pieces):
        n[i//2]|=((0 if p.color else 6)+p.piece_type-1)<<(4*(i%2))
    return RECORD.pack(int(b.occupied),bytes(n),cp,255,0 if b.turn else 1,index)
def key(r): return r[:24]+r[27:28]
def position(b): return " ".join(b.fen(en_passant="fen").split()[:4])
class Rejected(ValueError): pass
def select(row, min_depth, min_knodes, max_cp, stability_cp):
    f=row["fen"].split()
    if len(f)!=4: raise Rejected("not_fen4")
    b=chess.Board(row["fen"]+" 0 1")
    if not b.is_valid() or b.is_check() or b.is_game_over(): raise Rejected("illegal_or_terminal_or_check")
    ev=row["evals"]
    if not isinstance(ev,list) or not ev: raise Rejected("missing_eval")
    ranked=sorted(enumerate(ev), key=lambda x:-x[1]["depth"])
    i,e=ranked[0]
    if type(e["depth"]) is not int or type(e["knodes"]) is not int or e["depth"]<min_depth or e["knodes"]<min_knodes: raise Rejected("shallow")
    # PV order is only defined in grouped source. Never infer rank from HF flattened rows.
    p=e["pvs"][0]
    if "mate" in p or type(p.get("cp")) is not int: raise Rejected("mate_or_missing_cp")
    cp=p["cp"]
    if abs(cp)>max_cp: raise Rejected("extreme")
    moves=p["line"].split()
    if not 1<=len(moves)<=256: raise Rejected("missing_or_long_pv")
    m=b.parse_uci(moves[0])
    if b.is_capture(m) or m.promotion or b.gives_check(m): raise Rejected("tactical_best")
    replay=b.copy()
    for u in moves: replay.push(replay.parse_uci(u))
    # Independent depth measurement (not another PV of same search).
    lower=[(j,x) for j,x in ranked[1:] if x["depth"]<e["depth"] and x["depth"]>=min_depth-4]
    if not lower: raise Rejected("no_distinct_depth")
    j,x=lower[0]; p2=x["pvs"][0]
    if "mate" in p2 or type(p2.get("cp")) is not int or abs(cp-p2["cp"])>stability_cp: raise Rejected("unstable")
    if b.parse_uci(p2["line"].split()[0])!=m: raise Rejected("unstable_move")
    return b,cp,{"eval_index":i,"pv_index":0,"depth":e["depth"],"knodes":e["knodes"],"comparison_eval":j,"comparison_depth":x["depth"],"comparison_cp":p2["cp"],"pv":p["line"]}
def strata(b):
    def pawn(c): return "%016x"%int(b.pieces(chess.PAWN,c))
    counts=[[len(b.pieces(t,c)) for t in range(1,7)] for c in (chess.WHITE,chess.BLACK)]
    material=sum(sum(n*v for n,v in zip(s,(1,3,3,5,9,0))) for s in counts)
    phase=sum(sum(n*v for n,v in zip(s,(0,1,1,2,4,0))) for s in counts)
    return {"pawn_structure":[pawn(chess.WHITE),pawn(chess.BLACK)],"material":counts,"material_value":material,"phase_units":phase,"phase":"opening_like" if phase>=18 else "mid" if phase>=8 else "end"}
def gate(path,pin):
    if not path or not pin: return None
    if sha(path)!=pin: raise ValueError("gate digest mismatch")
    g=json.loads(P(path).read_text())
    # Receipt issued outside this pipeline after independent audit; no self-certification.
    if g.get("schema")!="BT_EXTERNAL_INDEPENDENT_GATE_V1" or g.get("source")!=SOURCE or g.get("license")!="CC0-1.0": raise ValueError("gate schema/source")
    if g.get("complete_global_coverage") is not True or g.get("protected_variants_complete") is not True: raise ValueError("incomplete exclusions")
    if g.get("score_perspective")!="white" or g.get("score_scale")!="verified_blackthink_cp": raise ValueError("grouped Lichess requires White convention")
    # Verify a separate evidence artifact by its exact bytes. This does not attest
    # the scientific truth or external reviewer identity; output stays quarantine.
    ev=g.get("normalization_evidence")
    if not isinstance(ev,dict) or not isinstance(ev.get("path"),str) or not isinstance(ev.get("sha256"),str): raise ValueError("independent normalization receipt required")
    ep=P(path).parent/ev["path"]
    if sha(ep)!=ev["sha256"]: raise ValueError("normalization receipt checksum")
    e=json.loads(ep.read_text())
    if (e.get("schema")!="BT_EXTERNAL_NORMALIZATION_RECEIPT_V1" or e.get("source_sha256")!=g.get("source_sha256") or e.get("score_perspective")!="white" or e.get("score_scale")!="verified_blackthink_cp" or e.get("outcome")!="PASS" or not e.get("methodology") or not e.get("reviewer")):
        raise ValueError("independent normalization receipt fields")
    if type(g.get("game_index_base")) is not int or not 0<=g["game_index_base"]<2**32: raise ValueError("reserved indices required")
    files=g.get("exclusions",[])
    if {x["role"] for x in files}!=ROLES: raise ValueError("all exclusion roles required")
    for x in files:
        p=P(path).parent/x["path"]
        if sha(p)!=x["sha256"] or type(x["rows"]) is not int or x["rows"]<1: raise ValueError("exclusion receipt")
        x["resolved"]=str(p)
    return g
def run(a):
    src=P(a.input); out=P(a.output)
    if src.stat().st_size>10*1024*1024 or not 1<=a.max_rows<=1000: raise ValueError("pilot cap 10MiB/1000 rows")
    if sha(src)!=a.source_sha: raise ValueError("source digest mismatch")
    g=gate(a.gate,a.gate_sha)
    if g and g.get("source_sha256")!=a.source_sha: raise ValueError("gate source mismatch")
    if out.exists(): raise ValueError("refuse overwrite")
    if g and g["game_index_base"]+a.max_rows>=2**32: raise ValueError("index overflow")
    out.mkdir(parents=True)
    db=sqlite3.connect(out/"keys.sqlite"); db.execute("CREATE TABLE keys(k BLOB PRIMARY KEY) WITHOUT ROWID")
    full=set(); reject=collections.Counter(); stats=collections.Counter(); clusters=collections.Counter(); roles=collections.Counter()
    if g:
        for f in g["exclusions"]:
            count=0
            with open(f["resolved"]) as fh:
                for line in fh:
                    k=bytes.fromhex(line.strip())
                    if len(k)!=25 or k[-1] not in (0,1): raise ValueError("exclusion key malformed")
                    db.execute("INSERT OR IGNORE INTO keys VALUES(?)",(k,));roles[f["role"]]+=1
                    count+=1
            if count!=f["rows"]: raise ValueError("exclusion counts")
        db.commit()
    accepted=0
    with open(src,encoding="utf-8") as inp, open(out/"quarantine.jsonl","w",encoding="utf-8") as q:
        for line_num,line in enumerate(inp,1):
            if line_num>a.max_rows: break
            try:
                row=json.loads(line); b,cp,meta=select(row,a.min_depth,a.min_knodes,a.max_cp,a.stability_cp)
                ident=position(b); st=strata(b); cluster=canon([st["material"],st["pawn_structure"]])
                k=key(pack(b,0,0))
                if ident in full: raise Rejected("exact_fen4_duplicate")
                if db.execute("SELECT 1 FROM keys WHERE k=?",(k,)).fetchone(): raise Rejected("network_duplicate_or_excluded")
                if clusters[cluster]>=a.cluster_cap: raise Rejected("cluster_cap")
                full.add(ident); db.execute("INSERT INTO keys VALUES(?)",(k,))
                clusters[cluster]+=1; stats[st["phase"]]+=1; stats["black" if not b.turn else "white"]+=1
                q.write(canon({"line":line_num,"source_sha256":a.source_sha,"fen4":ident,"original_cp_white":cp,"projected_cp_stm":cp if b.turn else -cp,"network_key":k.hex(),"strata":st,"selection":meta})+"\n")
                accepted+=1
            except Rejected as e: reject[str(e)]+=1
            except (ValueError,TypeError,KeyError,IndexError,AttributeError): reject["malformed_or_illegal"]+=1
    db.commit(); db.close()
    # Gate intentionally still emits ONLY quarantine. BTD enabling is a separate approved,
    # audited source normalization/identity + exact protected set admission operation.
    report={"schema":"BT_EXT_PILOT_V1","status":"QUARANTINE_NO_TRAINING","source_url":SOURCE,"source_version":a.source_version,"source_license":"CC0-1.0","source_sha256":a.source_sha,"quarantine_sha256":sha(out/"quarantine.jsonl"),"packer_ref":PACKER_REF,"packer_blob":PACKER_BLOB,"accepted":accepted,"reject":dict(reject),"strata":dict(stats),"distinct_material_pawn_clusters":len(clusters),"gate_receipt_verified":bool(g),"gate_sha256":a.gate_sha,"exclusion_roles_read":dict(roles),"full_history_known":False,"score_perspective":"white (official CloudEval schema)","normalization_receipt_bytes_verified":bool(g),"blackthink_scale_verified_by_this_pipeline":False,"label_target":"White-oriented source cp, projected STM by sign only; scale unverified; WDL unknown; no BTD export","perspective_reference":"https://raw.githubusercontent.com/lichess-org/api/master/doc/specs/schemas/CloudEval.yaml","config":{k:getattr(a,k) for k in ("max_rows","min_depth","min_knodes","max_cp","stability_cp","cluster_cap")}}
    (out/"report.json").write_text(canon(report)+"\n")
    return report
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",required=True); p.add_argument("--output",required=True)
    p.add_argument("--source-sha",required=True); p.add_argument("--source-version",required=True)
    p.add_argument("--gate"); p.add_argument("--gate-sha")
    for k,v in (("max-rows",1000),("min-depth",22),("min-knodes",100),("max-cp",600),("stability-cp",35),("cluster-cap",8)): p.add_argument("--"+k,type=int,default=v)
    a=p.parse_args()
    if any(getattr(a,k)<=0 for k in ("min_depth","min_knodes","max_cp","stability_cp","cluster_cap")) or bool(a.gate)!=bool(a.gate_sha): p.error("positive bounds and paired gate inputs required")
    print(canon(run(a)))
if __name__=="__main__": main()
