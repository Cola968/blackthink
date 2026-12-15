#!/usr/bin/env python3
"""Stage-0 scale selection of independent human positions (up to 1M). Same identity/split/exclusion machinery and
output format as n6_human_pack.py select (loadable by load_selection), but with a quiet-position prefilter and a denser
sampling stride so that ~1M positions need ~70-80k games.
Prefilter (labels are NOT consulted): ply >= START_PLY, every STRIDE-th ply (phase by game hash), side to move not in check,
previous move not a capture/promotion, more than one legal move, canonical key (incl. mirror) not excluded or seen.
Selection is game-ordered so any row prefix is a game-level prefix (nested subsets for the learning curve).
usage: n6_scale_select.py --pgn --source-review --exclude-game-hashes --exclude-csv ... --out [--seed 7 --max-positions 1000000]"""
import argparse,json,tempfile
from collections import Counter
from pathlib import Path
import chess,chess.pgn
from n6_human_pack import (START,RESULTS,game_hash,split_for,canonical_key,source_review,exclude_keys,exclude_games,
                           jsonl,write_json,sha)
def main():
    p=argparse.ArgumentParser()
    for k in ("pgn","source-review","exclude-game-hashes","out"):p.add_argument("--"+k,required=True,type=Path)
    p.add_argument("--exclude-csv",type=Path,nargs="+",required=True)
    p.add_argument("--seed",type=int,default=7);p.add_argument("--min-elo",type=int,default=2200)
    p.add_argument("--max-games",type=int,default=300000);p.add_argument("--max-positions",type=int,default=1000000)
    p.add_argument("--start-ply",type=int,default=28);p.add_argument("--stride",type=int,default=3)
    a=p.parse_args();pgn=a.pgn.resolve();out=a.out.resolve()
    if out.exists():raise SystemExit("selection output must be new")
    meta=source_review(pgn,a.source_review.resolve());keyset=exclude_keys(a.exclude_csv);blocked=exclude_games(a.exclude_game_hashes)
    stats=Counter();seen_games=set(blocked);seen_keys=set(keyset);rows=[];games=[]
    with pgn.open(encoding="utf-8-sig",errors="strict") as f:
        for index in range(a.max_games):
            g=chess.pgn.read_game(f)
            if g is None:break
            stats["games_read"]+=1;h=g.headers
            if (g.errors or h.get("Result") not in RESULTS or g.board().fen()!=START
                    or any(h.get(t,"").upper()=="BOT" for t in ("WhiteTitle","BlackTitle"))
                    or "bot" in h.get("Event","").lower()
                    or any(h.get(t,"").lower()=="blackthink" for t in ("White","Black"))):
                stats["games_rejected_header_or_parse"]+=1;continue
            try:
                if min(int(h.get("WhiteElo","")),int(h.get("BlackElo","")))<a.min_elo:
                    stats["games_rejected_rating"]+=1;continue
            except ValueError:
                stats["games_rejected_rating"]+=1;continue
            mv=list(g.mainline_moves());moves=[m.uci() for m in mv];gid=game_hash(moves)
            if gid in seen_games:stats["games_duplicate_or_excluded"]+=1;continue
            seen_games.add(gid);phase=int(gid[:8],16)%a.stride
            board=g.board();game_rows=[];last_tactical=False
            for ply,move in enumerate(mv):
                if board.is_game_over(claim_draw=False):raise ValueError("trajectory continues beyond terminal game")
                if ply>=a.start_ply and (ply-a.start_ply)%a.stride==phase:
                    stats["sampled_plies"]+=1
                    if board.is_check():stats["pre_in_check"]+=1
                    elif last_tactical:stats["pre_last_move_capture_or_promo"]+=1
                    elif board.legal_moves.count()<2:stats["pre_single_legal_move"]+=1
                    else:
                        fen=board.fen();k=canonical_key(fen)
                        if k in seen_keys:stats["positions_duplicate_or_excluded"]+=1
                        else:
                            seen_keys.add(k);white=RESULTS[h["Result"]]
                            game_rows.append({"fen":fen,"ply":ply,"wdl":white if board.turn else 2-white})
                last_tactical=board.is_capture(move) or bool(move.promotion)
                board.push(move)
            if not game_rows:continue
            gi=len(games);split=split_for(gid,a.seed)
            games.append({"game_index":gi,"game_sha256":gid,"source_ordinal":index,"moves":moves,"result":h["Result"],"split":split})
            for row in game_rows[:a.max_positions-len(rows)]:
                rows.append(dict(row,game_index=gi,split=split,id=len(rows)))
            if len(rows)%50000<len(game_rows):print(json.dumps({"games":len(games),"rows":len(rows)}),flush=True)
            if len(rows)>=a.max_positions:break
    stats["selected_games"]=len(games);stats["selected_rows"]=len(rows)
    counts=Counter(r["split"] for r in rows)
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent,prefix=".scale-select-") as tmp:
        dst=Path(tmp)/"selection";dst.mkdir()
        jsonl(dst/"positions.jsonl",rows);jsonl(dst/"games.jsonl",games)
        write_json(dst/"manifest.json",{"schema":1,"source_kind":"independent_human_games","pgn_sha256":sha(pgn),
            "source_review_sha256":sha(a.source_review),"source_review":meta,"seed":a.seed,"min_elo":a.min_elo,
            "prefilter":{"start_ply":a.start_ply,"stride":a.stride,"not_in_check":True,"previous_move_not_capture_or_promotion":True,"min_legal_moves":2},
            "rows":dict(counts),"stats":dict(stats),"positions_sha256":sha(dst/"positions.jsonl"),"games_sha256":sha(dst/"games.jsonl"),
            "exclusion_sha256":[sha(x) for x in a.exclude_csv],"excluded_game_hashes_sha256":sha(a.exclude_game_hashes),
            "excluded_game_hash_count":len(blocked),"release_approved":False})
        dst.rename(out)
    print(json.dumps({"selection":str(out),"rows":dict(counts),"stats":dict(stats)},indent=2))
main()
