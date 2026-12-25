#!/usr/bin/env python3
"""AG05 independent E070 pair/state coverage audit; fail-closed, read-only.
No pack writing, no scorer run, no release authorization. Python-chess required.
Always run with -B. Use only declared local authorized paths. JSON aggregate stdout.
Usage: python -B quality_gate.py --selftest
       python -B quality_gate.py --root /path/to/authorized/workspace
"""
import argparse, collections, csv, hashlib, json, statistics, struct
from pathlib import Path
import chess

def need(ok, explanation):
    if not ok:
        raise ValueError(explanation)

def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def network_key(b):
    def pack(board):
        nib = bytearray(16)
        pieces = sorted(board.piece_map().items())
        need(len(pieces) <= 32, "invalid piece count")
        for i, (_, p) in enumerate(pieces):
            code = (0 if p.color else 6) + p.piece_type - 1
            nib[i//2] |= code << (4*(i%2))
        return struct.pack("<Q", int(board.occupied)) + bytes(nib) + bytes([0 if board.turn else 1])
    return hashlib.sha256(min(pack(b), pack(b.transform(chess.flip_horizontal)),
                              pack(b.mirror()), pack(b.mirror().transform(chess.flip_horizontal)))).hexdigest()

def replay(row):
    moves = row["history_moves"]
    need(type(moves) is list and type(row["ply"]) is int and len(moves)==row["ply"], "history ply mismatch")
    b = chess.Board()
    for u in moves:
        need(type(u) is str, "non-string move")
        m = chess.Move.from_uci(u)
        need(m in b.legal_moves, "illegal history move")
        b.push(m)
    need(b.is_valid(), "invalid replay state")
    need(b.fen(en_passant="fen")==row["true_fen"], "true state/FEN mismatch")
    need(network_key(b)==row["canonical_sha256"], "network key mismatch")
    need(row["stm"] == ("white" if b.turn else "black"), "STM mismatch")
    need(row["phase"] == ("endgame" if len(b.piece_map())<=12 else "middlegame" if len(b.piece_map())<=24 else "opening"), "phase mismatch")
    need(not b.is_game_over(claim_draw=False), "terminal sample")
    for d in (20000,80000):
        need(type(row[f"actual{d}"]) is int and row[f"actual{d}"]==d, "nonexact node budget")
        need(type(row[f"label{d}"]) is int and abs(row[f"label{d}"])<31872, "mate/noninteger label")
        need(chess.Move.from_uci(row[f"best{d}"]) in b.legal_moves, "illegal teacher bestmove")
    need(type(row["wdl"]) is int and row["wdl"]==255, "WDL not unknown")
    need(row["split"] in ("train","validation"), "unknown split")
    return b

def stratum(row, b):
    # State-only attributes can be used in a future prespecified selection contract.
    legal = list(b.legal_moves)
    r = dict(phase_stm=row["phase"]+"/"+row["stm"],
             check=b.is_check(), legal_capture=any(b.is_capture(m) for m in legal),
             legal_promotion=any(m.promotion for m in legal),
             legal_check_option=any(b.gives_check(m) for m in legal),
             forcing_options_ge2=sum(bool(b.is_capture(m) or m.promotion or b.gives_check(m)) for m in legal)>=2,
             legal_ep=b.has_legal_en_passant(), any_castle_right=bool(b.castling_rights),
             legal_castle=any(b.is_castling(m) for m in legal),
             repetition2=b.is_repetition(2), halfmove50=b.halfmove_clock>=50,
             legal_moves_le8=len(legal)<=8,
             pawn_endgame=not any(b.pieces(p,c) for p in (chess.KNIGHT,chess.BISHOP,chess.ROOK,chess.QUEEN) for c in (chess.WHITE,chess.BLACK)),
             rook_endgame=bool(b.pieces(chess.ROOK,chess.WHITE) and b.pieces(chess.ROOK,chess.BLACK)) and not any(b.pieces(p,c) for p in (chess.KNIGHT,chess.BISHOP,chess.QUEEN) for c in (chess.WHITE,chess.BLACK)),
             passed_pawn=any(all(not (abs(chess.square_file(x)-chess.square_file(y))<=1 and ((chess.square_rank(y)>chess.square_rank(x)) if c else (chess.square_rank(y)<chess.square_rank(x)))) for y in b.pieces(chess.PAWN,not c)) for c in (chess.WHITE,chess.BLACK) for x in b.pieces(chess.PAWN,c)))
    # Label-dependent attributes are diagnostic ONLY; not selection/holdout criteria.
    m20=chess.Move.from_uci(row["best20000"]); m80=chess.Move.from_uci(row["best80000"])
    r.update(bestmove_changed=m20!=m80, abs_label_delta100=abs(row["label20000"]-row["label80000"])>=100,
             cp_sign_change=row["label20000"]*row["label80000"]<0,
             best20_tactical=bool(b.is_capture(m20) or m20.promotion or b.gives_check(m20)),
             best80_tactical=bool(b.is_capture(m80) or m80.promotion or b.gives_check(m80)))
    return r

def aggregate(rows):
    counts=collections.defaultdict(collections.Counter)
    games=collections.defaultdict(set)
    per_game=collections.defaultdict(list)
    ids=set(); keys=set(); split_of={}
    for row in rows:
        b=replay(row); k=row["canonical_sha256"]
        need(type(row["id"]) is int and row["id"] not in ids, "duplicate/malformed row ID")
        need(k not in keys, "duplicate network-visible state")
        ids.add(row["id"]); keys.add(k)
        gid=row["game_id"]; need(type(gid) is str and gid, "bad game ID")
        split=row["split"]; need(split_of.setdefault(gid,split)==split, "cross-split game leakage")
        per_game[gid].append(row["ply"])
        counts[split]["rows"]+=1; games[split].add(gid)
        for key,val in stratum(row,b).items():
            if key=="phase_stm":
                counts[split][key+":"+val]+=1
            elif val:
                counts[split][key]+=1
        counts[split]["label_clipped20"]+=abs(row["label20000"])>1000
        counts[split]["label_clipped80"]+=abs(row["label80000"])>1000
    for plies in per_game.values():
        it=sorted(plies)
        need(len(it)<=4 and all(b-a>=12 for a,b in zip(it,it[1:])), "game sample cap/spacing violation")
    metrics={s:dict(n=counts[s]["rows"], games=len(games[s]),
                    counts=dict(sorted(counts[s].items()))) for s in ("train","validation")}
    return metrics

def audit(root):
    f=root/"day25-expansion/fresh80k"; source=root/"day25-expansion/fresh-pilot"
    gpath=f/"FRESH80K-GATE.json"; cpath=f/"FRESH80K-CONTRACT.json"; rows_path=f/"MATCHED-FRESH80K-ROWS.jsonl"
    g=json.loads(gpath.read_text()); c=json.loads(cpath.read_text())
    need(g["status"]=="FRESH_ONLY_E070_MATCHED_LABEL_GATE_PASS", "unexpected gate identity")
    need(g["contract_sha256"]==sha(cpath) and g["matched_sha256"]==sha(rows_path), "contract/source SHA mismatch")
    need(g["source_gate_sha256"]==sha(source/"FRESH-RESEARCH-GATE.json")==c["source_gate_sha256"], "parent gate SHA mismatch")
    need(c["source_matched_sha256"]==sha(source/"MATCHED-ROWS.jsonl"), "original matched SHA mismatch")
    for name in ("global_historical_clearance","v10_research_gate_passed","production_gate_approved","champion_approved"):
        need(g.get(name) is False, "missing or altered BLOCK flag: "+name)
    need(len(g["unknown_historical_overlap"])==4 and g["unknown_historical_overlap"]==c["unknown_historical_overlap"], "missing exclusions not recorded")
    originals=list(map(json.loads,(source/"MATCHED-ROWS.jsonl").open()))
    rows=list(map(json.loads,rows_path.open()))
    orig_by_id={r["id"]:r for r in originals}
    need(len(orig_by_id)==len(originals), "duplicate original ID")
    added={"actual80000","best80000","label80000"}
    for r in rows:
        need(r["id"] in orig_by_id and {k:v for k,v in r.items() if k not in added}==orig_by_id[r["id"]], "20k source identity changed")
    kept={r["id"] for r in rows}
    need([r["id"] for r in originals if r["id"] in kept]==[r["id"] for r in rows], "changed source ordering")
    report=aggregate(rows)
    need({k:v["n"] for k,v in report.items()}==g["matched_rows"], "matched count mismatch")
    need(len(originals)-len(rows)==sum(g["excluded"].values()), "dropped count mismatch")
    # Verify both BTD packs and exact record identity except signed int16 score.
    for depth in ("20000","80000"):
        info=g["packs"][depth]; pack=f/info["directory"]
        need(sha(pack/"manifest.json")==info["manifest_sha256"], "pack manifest mismatch")
        for file in info["files"]:
            p=pack/file["file"]; need(sha(p)==file["sha256"] and p.stat().st_size==32*file["rows"], "pack file mismatch")
    for s in ("train","validation"):
        p20=f/g["packs"]["20000"]["directory"]/(s+"-000.btd")
        p80=f/g["packs"]["80000"]["directory"]/(s+"-000.btd")
        ar=p20.read_bytes(); br=p80.read_bytes()
        rs=[r for r in rows if r["split"]==s]
        need(len(ar)==len(br)==32*len(rs), "byte count mismatch")
        for i,r in enumerate(rs):
            a=ar[32*i:32*i+32]; b=br[32*i:32*i+32]
            need(a[:24]==b[:24] and a[26:]==b[26:], "pair differs outside score")
            need(a[26]==b[26]==255, "pack WDL mismatch")
            need(struct.unpack_from("<h",a,24)[0]==max(-1000,min(1000,r["label20000"])) and struct.unpack_from("<h",b,24)[0]==max(-1000,min(1000,r["label80000"])), "label bytes mismatch")
    return dict(status="AUDIT_PASS_NOT_RELEASE",gate_sha256=sha(gpath),rows_sha256=sha(rows_path),
        metrics=report, historical_gate="BLOCK", training_authorized=False,
        historical_missing=g["unknown_historical_overlap"], quality_limit="counts not evidence of strength",
        label_dependent_strata="diagnostics only; never choose test rows based on these")

def fixture(moves, rid, split="train", gid="synthetic"):
    b=chess.Board()
    for u in moves: b.push_uci(u)
    best=next(iter(b.legal_moves)).uci()
    return dict(history_moves=moves, ply=len(moves), true_fen=b.fen(en_passant="fen"), canonical_sha256=network_key(b),
                phase="endgame" if len(b.piece_map())<=12 else "middlegame" if len(b.piece_map())<=24 else "opening",
                stm="white" if b.turn else "black", actual20000=20000, actual80000=80000,
                label20000=13, label80000=18, best20000=best,best80000=best,wdl=255, id=rid, game_id=gid,split=split)

def selftest():
    from copy import deepcopy
    normal=fixture(["e2e4","a7a6","e4e5","d7d5"],1)
    need(replay(normal).has_legal_en_passant(),"EP fixture defective")
    repeated=fixture(["g1f3","g8f6","f3g1","f6g8"],2,gid="cycle")
    need(replay(repeated).is_repetition(2),"repetition fixture defective")
    aggregate([normal,repeated])
    def reject(name, fn):
        try:fn()
        except (ValueError, KeyError, TypeError): return name
        raise RuntimeError("negative fixture accepted: "+name)
    def mutate(name,key,val):
        x=deepcopy(normal);x[key]=val
        return reject(name,lambda:replay(x))
    bad=[mutate("ep removed despite same pieces","true_fen",normal["true_fen"].replace(" d6 "," - ")),
         mutate("castle rights altered","true_fen",normal["true_fen"].replace(" KQkq "," - ")),
         mutate("halfmove altered","true_fen",repeated["true_fen"]),
         mutate("short history","history_moves",normal["history_moves"][:-1]),
         mutate("nonexact budget","actual80000",79999),
         mutate("illegal bestmove","best80000","a1a8"),
         mutate("canonical identity mismatch","canonical_sha256","0"*64),
         mutate("mate label","label80000",32000),
         mutate("known WDL","wdl",1),
         reject("duplicate row",lambda:aggregate([normal,normal])),
         reject("same game split leakage",lambda:aggregate([normal,fixture(["d2d4"],3,"validation")]))]
    return dict(status="PASS",positive=2,negative=len(bad),negatives=bad,training_authorized=False)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path);p.add_argument("--selftest",action="store_true");a=p.parse_args()
    need(bool(a.root)^a.selftest,"choose --root or --selftest")
    print(json.dumps(selftest() if a.selftest else audit(a.root),sort_keys=True))
