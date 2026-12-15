#!/usr/bin/env python3
"""Small, offline human-PGN pilot for N6. Own Blackthink labels only.

Selection is deterministic and independent of labels. Preserve game identity
and history; exclude exact/mirrored model keys across all selected splits.
No automatic QC approval, training, data download or deployment.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import random
import re
import tempfile

from n6_training_reference import pack_fen, key_record, pieces_from_fen, sha
from n6_wdl_pilot import TEACHER_SHA

ENGINE_SHA="5f101e9260f516e0de9bde658f3d76045801d3ead2be402bc7102dd670277410"
PARAMS={"CorrHist":0,"GuardKingPressure":0,"IIR":0,"Singular":0,
        "TM07":1,"ThreatLMR":1,"ThreatOrdering":1}
START="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
RESULTS={"1-0":2,"1/2-1/2":1,"0-1":0}
LABEL_NODES=40000
QC_NODES=100000
MIN_TRAIN_ROWS=8192


def stable_hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def mirror_fen_key(fen):
    """Use exactly the deployed model identity: board pieces + side, no rights/history."""
    pieces, side = pieces_from_fen(fen)
    pp=sorted((sq^56,1-c,t) for sq,c,t in pieces)
    occ=sum(1<<sq for sq,_,_ in pp)
    nib=bytearray(16)
    for k,(_,c,t) in enumerate(pp):
        nib[k//2]|=(6*c+t)<<(4*(k%2))
    return occ.to_bytes(8,"little")+bytes(nib)+bytes([1-side])


def canonical_key(fen):
    return min(key_record(pack_fen(fen)),mirror_fen_key(fen))


def game_hash(moves):
    return stable_hash(START+"\n"+" ".join(moves))


def split_for(game_id, seed):
    return "validation" if int(stable_hash(f"{seed}:split:{game_id}")[:16],16)%100<10 else "train"


def source_review(pgn, review):
    r=json.loads(review.read_text())
    if (r.get("pgn_sha256")!=sha(pgn) or r.get("independent_human_games") is not True
            or r.get("source_game_independence_verified") is not True
            or any(not isinstance(r.get(k),str) or not r[k].strip() for k in ("source","license","reviewer"))):
        raise ValueError("reviewed and hash-bound human source/license/game independence required")
    return r


def exclude_keys(paths):
    keys=set()
    for path in paths:
        delimiter="\t" if path.suffix.lower()==".tsv" else ","
        with path.open(encoding="utf-8-sig",newline="") as f:
            reader=csv.DictReader(f,delimiter=delimiter)
            if not reader.fieldnames or "fen" not in reader.fieldnames:
                raise ValueError("exclusion suite needs a fen column: "+str(path))
            n=0
            for row in reader:
                keys.add(canonical_key(row["fen"]));n+=1
            if not n:raise ValueError("empty exclusion suite")
    if not keys:raise ValueError("exclude known dev, historical and sealed prospective suites")
    return keys


def exclude_games(path):
    ids=set(path.read_text().split())
    if not ids or any(not re.fullmatch(r"[a-f0-9]{64}",h) for h in ids):
        raise ValueError("need known evaluation-source full trajectory hashes")
    return ids


def candidates(pgn,excluded,blocked_games,seed,max_games,max_positions,min_elo):
    import chess.pgn
    stats=Counter();seen_games=set(blocked_games);seen_keys=set(excluded);rows=[];games=[]
    with pgn.open(encoding="utf-8-sig",errors="strict") as f:
        for index in range(max_games):
            g=chess.pgn.read_game(f)
            if g is None:break
            stats["games_read"]+=1
            h=g.headers
            if (g.errors or h.get("Result") not in RESULTS or g.board().fen()!=START
                    or any(h.get(t,"").upper()=="BOT" for t in ("WhiteTitle","BlackTitle"))
                    or "bot" in h.get("Event","").lower()
                    or any(h.get(t,"").lower()=="blackthink" for t in ("White","Black"))):
                stats["games_rejected_header_or_parse"]+=1;continue
            try:
                if min(int(h.get("WhiteElo","")),int(h.get("BlackElo","")))<min_elo:
                    stats["games_rejected_rating"]+=1;continue
            except ValueError:
                stats["games_rejected_rating"]+=1;continue
            moves=[m.uci() for m in g.mainline_moves()]
            gid=game_hash(moves)
            if gid in seen_games:
                stats["games_duplicate_or_excluded"]+=1;continue
            seen_games.add(gid)
            board=g.board();game_rows=[]
            for ply,move in enumerate(g.mainline_moves()):
                if board.is_game_over(claim_draw=False):
                    raise ValueError("trajectory continues beyond terminal game")
                # sample every fourth ply, both colors (phase alternates by game hash).
                phase=int(gid[:8],16)%4
                if ply>=12 and (ply-12)%4==phase and not board.is_check():
                    fen=board.fen()
                    k=canonical_key(fen)
                    if k in seen_keys:stats["positions_duplicate_or_excluded"]+=1
                    else:
                        seen_keys.add(k)
                        white=RESULTS[h["Result"]]
                        game_rows.append({"fen":fen,"ply":ply,"wdl":white if board.turn else 2-white})
                board.push(move)
            if not game_rows:continue
            game_index=len(games)
            split=split_for(gid,seed)
            games.append({"game_index":game_index,"game_sha256":gid,"source_ordinal":index,
                          "moves":moves,"result":h["Result"],"split":split})
            for row in game_rows[:max_positions-len(rows)]:
                rows.append(dict(row,game_index=game_index,split=split,id=len(rows)))
            if len(rows)>=max_positions:break
    stats["selected_games"]=len(games);stats["selected_rows"]=len(rows)
    return rows,games,dict(stats)


def jsonl(path,records):
    with path.open("x",encoding="utf-8",newline="\n") as f:
        for r in records:f.write(json.dumps(r,sort_keys=True,separators=(",",":"))+"\n")


def write_json(path,obj):
    path.write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n",encoding="utf-8")


def select(args):
    pgn=args.pgn.resolve();review=args.source_review.resolve()
    out=args.out.resolve()
    if out.exists():raise ValueError("selection output must be new")
    if not (8192<=args.max_positions<=250000 and 1<=args.max_games<=200000 and 0<=args.min_elo<=3000):
        raise ValueError("invalid bounded pilot limits")
    meta=source_review(pgn,review);keyset=exclude_keys(args.exclude_csv);gameset=exclude_games(args.exclude_game_hashes)
    rows,games,stats=candidates(pgn,keyset,gameset,args.seed,args.max_games,args.max_positions,args.min_elo)
    counts=Counter(r["split"] for r in rows)
    if counts["train"]<MIN_TRAIN_ROWS or not counts["validation"]:raise ValueError("insufficient selected positions, larger reviewed PGN needed")
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent,prefix=".human-select-") as tmp:
        dst=Path(tmp)/"selection";dst.mkdir()
        jsonl(dst/"positions.jsonl",rows);jsonl(dst/"games.jsonl",games)
        write_json(dst/"manifest.json",{"schema":1,"source_kind":"independent_human_games","pgn_sha256":sha(pgn),
            "source_review_sha256":sha(review),"source_review":meta,
            "seed":args.seed,"min_elo":args.min_elo,"rows":dict(counts),"stats":stats,
            "positions_sha256":sha(dst/"positions.jsonl"),"games_sha256":sha(dst/"games.jsonl"),
            "exclusion_sha256":[sha(p) for p in args.exclude_csv],
            "excluded_game_hashes_sha256":sha(args.exclude_game_hashes),
            "excluded_game_hash_count":len(gameset),"release_approved":False})
        if sha(pgn)!=meta["pgn_sha256"]:raise ValueError("source changed during selection")
        if out.exists():raise ValueError("selection destination appeared during processing")
        dst.rename(out)
    print(json.dumps({"selection":str(out),"rows":dict(counts),"stats":stats,"training":False},indent=2))


def load_selection(root):
    root=root.resolve();m=json.loads((root/"manifest.json").read_text())
    if (m.get("source_kind")!="independent_human_games" or sha(root/"positions.jsonl")!=m["positions_sha256"]
            or sha(root/"games.jsonl")!=m["games_sha256"]):
        raise ValueError("selection provenance mismatch")
    rows=[json.loads(s) for s in (root/"positions.jsonl").read_text().splitlines()]
    games=[json.loads(s) for s in (root/"games.jsonl").read_text().splitlines()]
    seen=set();gids=set()
    for i,g in enumerate(games):
        if (g["game_index"]!=i or g["game_sha256"]!=game_hash(g["moves"]) or g["game_sha256"] in gids
                or g["split"]!=split_for(g["game_sha256"],m["seed"]) or g["result"] not in RESULTS):
            raise ValueError("invalid game identity/split")
        gids.add(g["game_sha256"])
    counts=Counter()
    for i,r in enumerate(rows):
        if not (r["id"]==i and 0<=r["game_index"]<len(games)):
            raise ValueError("invalid row identity")
        g=games[r["game_index"]];k=canonical_key(r["fen"])
        if (r["split"]!=g["split"] or k in seen or not 0<=r["ply"]<len(g["moves"])
                or r["wdl"] not in (0,1,2)):
            raise ValueError("split, duplicate, ply or result mismatch")
        stm=pieces_from_fen(r["fen"])[1]
        white=RESULTS[g["result"]]
        if r["wdl"]!=(white if stm==0 else 2-white):
            raise ValueError("source WDL perspective mismatch")
        seen.add(k);counts[r["split"]]+=1
    if dict(counts)!=m["rows"]:raise ValueError("selection row count mismatch")
    return m,rows,games


def recheck_exclusions(m,rows,games,paths,game_path):
    if ([sha(p) for p in paths]!=m["exclusion_sha256"]
            or sha(game_path)!=m["excluded_game_hashes_sha256"]):
        raise ValueError("exclusion inputs differ from selection")
    blocked=exclude_keys(paths);blocked_games=exclude_games(game_path)
    if any(canonical_key(r["fen"]) in blocked for r in rows):
        raise ValueError("exact or mirrored holdout key reached selection")
    if any(g["game_sha256"] in blocked_games for g in games):
        raise ValueError("excluded source trajectory reached selection")


def board_for(row,game):
    import chess
    b=chess.Board()
    for move in game["moves"][:row["ply"]]:b.push(b.parse_uci(move))
    expected=RESULTS[game["result"]]
    if b.fen()!=row["fen"] or row["wdl"]!=(expected if b.turn else 2-expected) or b.is_check():
        raise ValueError("position provenance mismatch")
    return b


def label_block(engine,net,block,games,nodes,quiet_only):
    import chess.engine
    result=[]
    with chess.engine.SimpleEngine.popen_uci(str(engine),timeout=120) as e:
        options={"EvalFile":str(net),"Threads":1,"Hash":16,"Move Overhead":0,**PARAMS}
        if not all(k in e.options for k in options):raise ValueError("pinned Teacher UCI options unavailable")
        e.configure(options)
        for row in block:
            b=board_for(row,games[row["game_index"]])
            info=e.analyse(b,chess.engine.Limit(nodes=nodes),game=object())
            if not info.get("pv") or "score" not in info or info.get("upperbound") or info.get("lowerbound"):
                result.append((row,None,"no_exact_score"));continue
            move=info["pv"][0];score=info["score"].pov(b.turn).score()
            if move not in b.legal_moves:raise ValueError("teacher returned illegal move")
            if score is None:
                result.append((row,None,"mate"));continue
            if not -1000<=score<=1000:
                result.append((row,None,"large_score"));continue
            if quiet_only and (b.is_capture(move) or move.promotion):
                result.append((row,None,"tactical_bestmove"));continue
            if info.get("nodes",0)<=0 or info.get("depth",0)<=0:
                raise ValueError("missing teacher nodes/depth")
            result.append((row,{"score_cp":int(score),"best":move.uci(),
                        "nodes":info["nodes"],"depth":info["depth"]},"accepted"))
    return result


def pack_result(rows, out):
    """Write all accepted positions in split-specific shards, reject duplicate keys."""
    counts=Counter();seen=set();files=[]
    with (out/"train-00000.btd").open("xb") as tr,(out/"validation-00000.btd").open("xb") as va:
        streams={"train":tr,"validation":va}
        for row,lab,_ in rows:
            if lab is None:continue
            k=canonical_key(row["fen"])
            if k in seen or row["split"] not in streams:raise ValueError("accepted split/key mismatch")
            seen.add(k);cp=lab["score_cp"]
            if not -1000<=cp<=1000 or row["wdl"] not in (0,1,2):raise ValueError("invalid label")
            streams[row["split"]].write(pack_fen(row["fen"],cp,row["wdl"],row["game_index"]))
            counts[row["split"]]+=1
    if counts["train"]<MIN_TRAIN_ROWS or not counts["validation"]:raise ValueError("insufficient eligible teacher labels")
    for split in ("train","validation"):
        p=out/(split+"-00000.btd")
        files.append({"file":p.name,"split":split,"rows":counts[split],"sha256":sha(p)})
    return dict(counts),files


def label(args):
    engine,net,out,root=(x.resolve() for x in (args.engine,args.net,args.out,args.selection))
    if not (args.execute and args.exclusive_cpu_confirmed):
        raise ValueError("requires explicit execution and exclusive CPU handoff")
    if sha(engine)!=ENGINE_SHA or sha(net)!=TEACHER_SHA:
        raise ValueError("exact qualified N5.1 UCI teacher and C_R2 required")
    if not 1<=args.workers<=12 or out.exists():raise ValueError("invalid workers or existing pack")
    m,rows,games=load_selection(root)
    if (sha(args.source_pgn)!=m["pgn_sha256"] or sha(args.source_review)!=m["source_review_sha256"]
            or source_review(args.source_pgn,args.source_review)!=m["source_review"]):
        raise ValueError("original human data or source receipt differs from selection")
    recheck_exclusions(m,rows,games,args.exclude_csv,args.exclude_game_hashes)
    if len(rows)>250000:raise ValueError("pilot exceeds bounded selection")
    config={"engine_sha256":ENGINE_SHA,"net_sha256":TEACHER_SHA,"hash_mb":16,"threads":1,
            "search_params":PARAMS,"nodes":LABEL_NODES,"qc_nodes":QC_NODES,"source_manifest_sha256":sha(root/"manifest.json")}
    blocks=[rows[i:i+256] for i in range(0,len(rows),256)]
    results=[]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for i,rs in enumerate(pool.map(lambda b:label_block(engine,net,b,games,LABEL_NODES,True),blocks),1):
            results.extend(rs)
            if i%10==0 or i==len(blocks):print(json.dumps({"blocks":i,"total_blocks":len(blocks),"labels":len(results)}),flush=True)
    accepted=[(row,lab,why) for row,lab,why in results if lab is not None]
    rng=random.Random(20261215)
    per_split={}
    for split in ("train","validation"):
        population=[x for x in accepted if x[0]["split"]==split]
        sample=rng.sample(population,min(64,len(population)))
        if not sample:raise ValueError("empty QC split")
        deep=label_block(engine,net,[x[0] for x in sample],games,QC_NODES,False)
        diff=[];flips=0;deep_missing=0;best_changes=0
        for (_,a,_),(_,b,_) in zip(sample,deep):
            if b is None:deep_missing+=1;continue
            z=a["score_cp"];w=b["score_cp"];diff.append(abs(z-w))
            flips+=z*w<0;best_changes+=a["best"]!=b["best"]
        per_split[split]={"sample":len(sample),"finite_pairs":len(diff),"deep_missing":deep_missing,
            "mae_cp":sum(diff)/len(diff) if diff else None,"max_abs_cp":max(diff) if diff else None,
            "sign_changes":flips,"bestmove_changes":best_changes}
    if sha(engine)!=ENGINE_SHA or sha(net)!=TEACHER_SHA:raise ValueError("teacher changed during labeling")
    m2,_,_=load_selection(root)
    if m2!=m:raise ValueError("selection changed during labeling")
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent,prefix=".human-pack-") as temp:
        p=Path(temp)/"pack";p.mkdir()
        counts,files=pack_result(results,p)
        # Keep selected source IDs, game history, and exact fens in immutable input
        # selection files; label receipt points back to these bytes.
        jsonl(p/"labels.jsonl",(dict(id=r["id"],game_index=r["game_index"],label=l,disposition=w) for r,l,w in results))
        manifest={"schema":1,"format":"BTDATA1","record_bytes":32,"rows":counts,"files":files,
            "source_kind":"independent_human_games","source_selection_sha256":config["source_manifest_sha256"],
            "teacher":config,"label_receipt_sha256":sha(p/"labels.jsonl"),
            "status":"quarantine-awaiting-human-qc","release_approved":False}
        write_json(p/"manifest.json",manifest)
        qc={"pack_manifest_sha256":sha(p/"manifest.json"),"config":config,"rows":counts,
            "label_filters":dict(Counter(w for _,_,w in results)),"deeper_same_teacher_sample":per_split,
            "selection_exclusion_sha256":m["exclusion_sha256"],"excluded_game_hashes_sha256":m["excluded_game_hashes_sha256"],
            "label_qc_passed":False,"scope":"Deeper same-teacher consistency only, not independent truth or release approval."}
        write_json(p/"qc.json",qc)
        src=m["source_review"]
        write_json(p/"human-review-template.json",{"pack_manifest_sha256":sha(p/"manifest.json"),
            "source_kind":"independent_human_games","source":src["source"],"license":src["license"],
            "reviewer":"","qc_report_sha256":sha(p/"qc.json"),"game_split_verified":False,
            "source_game_independence_verified":False,"holdout_exact_and_mirror_excluded":False,"label_qc_passed":False})
        if out.exists():raise ValueError("pack destination appeared during processing")
        p.rename(out)
    print(json.dumps({"pack":str(out),"rows":counts,"qc":per_split,"release_approved":False},indent=2))


def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest="mode",required=True)
    s=sub.add_parser("select")
    for key in ("pgn","source-review","exclude-game-hashes","out"):s.add_argument("--"+key,required=True,type=Path)
    s.add_argument("--exclude-csv",type=Path,nargs="+",required=True)
    s.add_argument("--seed",type=int,default=6);s.add_argument("--min-elo",type=int,default=2200)
    s.add_argument("--max-games",type=int,default=100000);s.add_argument("--max-positions",type=int,default=100000)
    l=sub.add_parser("label")
    for key in ("engine","net","selection","out","source-pgn","source-review","exclude-game-hashes"):l.add_argument("--"+key,required=True,type=Path)
    l.add_argument("--exclude-csv",type=Path,nargs="+",required=True)
    l.add_argument("--workers",type=int,default=6);l.add_argument("--execute",action="store_true");l.add_argument("--exclusive-cpu-confirmed",action="store_true")
    a=parser.parse_args()
    (select if a.mode=="select" else label)(a)
if __name__=="__main__":main()
