#!/usr/bin/env python3
"""AG05 independent fresh source-only pilot. No labeler/trainer import or invocation.
Must be substantively reviewed by coordinator and assigned exclusive lease before --execute.
Only reads pinned historical membership/paths for exclusion; never uses old rows for generation.
"""
import argparse,ast,collections,hashlib,io,json,math,os,random,re,subprocess,sys,time
from pathlib import Path
TRAIN,DEV=12000,3000
SEED=2600350000
ATTEMPTS=18000
BATCH=32
CAP=48*1024**2
FLOOR=2*1024**3
RESERVE=640*1024**2
MARGIN=16*1024**2
FULL_CAP=(TRAIN+DEV+2*4096)*8192+16*1024**2
RUN="AG05-RARE-FRESH-SOURCE-V2-R2-20261225T2014Z"
PIN_PLAN="bcbea47675f605e7c79260440dfcd6d09643a83d6442d60c5280334a9b372d9b"
PIN_PRODUCE="292c52f28f69bfc9682ecb4d0fe5e913575110a7d0d0dd8395de1b722993803b"
PINS={
"gen17-night/selfplay_equalgame_scout_realized_noteacher":"d86341dc967c8f95a1456eff9b616e7911c482f93ba4f85925d90c6354404920",
"gen17-night/selfplay_equalgame_scout_realized_noteacher.cpp":"ccc4a5ccbd82bc8aba98d6682d668bf9d6546b59d514fa1b0e9a3d0054403517",
"gen17-recovery/gen13-c0.bnn":"134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96",
"gen17-night/realized-parity-receipt.json":"6168316e945afa34dfc98b0c00e79de849d3b814abf1b146557b387f02c44000",
"day25-expansion/fresh-pilot/COMPLETE-GAMES.jsonl":"74da17876901e1ea852960fd998cf46bbe7d5b64ba21f7cd99c528072750192a",
"day25-expansion/fresh-pilot/FROZEN-ROWS.jsonl":"61542d09262fa5cc07562a0f0ec44e32cbcc468ffd60d0e6c2cd9e8be666dc2c",
"day25-expansion/fresh80k/MATCHED-FRESH80K-ROWS.jsonl":"9d4efa6243594dfaedd9f982388a8fce059ff9f314563b75d26a021d2cbf9106",
"day25-expansion/current-wide-v3/real-pilot/WIDTH-OPENINGS-PLAN.json":"6fb7f480abadcc837807df175946299eff9d796eea065cedfdf4ae7bd622d447",
"day25-expansion/current-wide-v3/active-width-lr/WIDTH-OPENINGS-PLAN.json":"096b2e292783981f8ccc49fb7423bc0ff2493a0dcb88bd21bb6361869def14c7",
"day25-expansion/agent05-fs-smoke/ACTUAL-FS-RECEIPT.json":"86c50b4dd00d14db2c5cde22e6a0c72da59acb9d9ff114caaf74172ceb1a8470"}
PINS.update({"day25-expansion/current-wide-v3/real-pilot/RESEARCH-ONLY-E062-SCREEN/seed79-H1024-vs-H512/ACTUAL.pgn":"355a60d877d3ae8496570653d90072077901f89cde87faa47f7881582c287ba3","day25-expansion/current-wide-v3/real-pilot/RESEARCH-ONLY-E062-SCREEN/seed79-H768-vs-H512/ACTUAL.pgn":"fd4fb92a60379470adc9da4585bd2c106624523d59cfda4f3eb4ebd707bab9be","day25-expansion/current-wide-v3/real-pilot/RESEARCH-ONLY-E062-SCREEN/seed83-H1024-vs-H512/ACTUAL.pgn":"f2eecdfada754a015a2c384020bcd47be49ec9b94dc9abcb9369f5864571e0d2","day25-expansion/current-wide-v3/real-pilot/RESEARCH-ONLY-E062-SCREEN/seed83-H768-vs-H512/ACTUAL.pgn":"f0c6e313af0522b5de42a2800e3d8b544d1b5afdc2243ef922d5a9b96bc4ab5f","day25-expansion/current-wide-v3/active-width-lr/RESEARCH-ONLY-E066-SCREEN/seed79-H768-LR2-vs-H512/ACTUAL.pgn":"a2c7cd99d98a0b1e8ade6aa0abb79b09accd3dd95fb0858fc16396c7e761292c","day25-expansion/current-wide-v3/active-width-lr/RESEARCH-ONLY-E066-SCREEN/seed83-H768-LR2-vs-H512/ACTUAL.pgn":"7241c2bd58865f0742b839c7b2e5895a616dafb581f8bcc1daa071d45112df14"})
PINS.update({"day25-expansion/agent05-fresh-source-small/CONTRACT.json":"47cd5276b6f31c5c17ae0a7cded31fc3e67ec6c961f7dafbb7565456da29ee96",
"day25-expansion/agent05-fresh-source-small/HOLDOUT.jsonl":"67a7f7dec40359976549045cc130800893858c68977d54a0ef516ddd65900c68",
"day25-expansion/agent05-fresh-source-small/JOBS.jsonl":"f03d184f05cdfe1b114b2c40cd58beee2a0fcde558bd1266e4688504d049cdc5",
"day25-expansion/agent05-fresh-source-small/FROZEN-SOURCE-ROWS.jsonl":"ef3a3a42dda3e5ce8b52d3ff12dcddbfca349c61ffd90f68281c0cf73892d208",
"day25-expansion/agent05-fresh-source-small/SOURCE-REPORT.json":"998fe109cef4e6fd9b4c6a2d10fa55c0fa81015848ecedaf45881ce962140f8c"})
def historical_path_in_scope(ply,nonstandard=False):return nonstandard or ply>=10
def need(ok,msg):
    if not ok:raise ValueError(msg)
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":")).encode()
def h(v):return hashlib.sha256(v).hexdigest()
def sha(p):
    with p.open("rb")as f:return hashlib.file_digest(f,"sha256").hexdigest()
def jl(rows):return b"".join(canon(x)+b"\n" for x in rows)
def readj(p):
    with p.open()as f:
        for l in f: yield json.loads(l)
def split(i):return "validation" if hashlib.sha256(f"{RUN}:SPLIT:{i}".encode()).digest()[0]<52 else "train"
def preflight(root,used=0,add=0,initial=False):
    s=os.statvfs(root);total=s.f_blocks*s.f_frsize;free=s.f_bavail*s.f_frsize
    floor=max(FLOOR,(total+9)//10);need(used+add<=CAP,"source cap")
    required=floor+RESERVE+max(CAP-used,FULL_CAP if initial else 0)+MARGIN
    return dict(total=total,free=free,floor=floor,reserve=RESERVE,margin=MARGIN,source_cap=CAP,
        full_two_arm_cap=FULL_CAP,required=required,ok=free>=required)
def write_new(d,name,b):
    # Atomic no-replace regular-file publication. Partial file remains on failure.
    used=sum(p.stat().st_size for p in d.iterdir() if p.is_file())
    need(preflight(d,used,len(b))["ok"],"disk hard stop")
    pending=d/(".pending-"+name);dest=d/name
    need(not dest.exists() and not pending.exists(),"must not overwrite")
    with pending.open("xb")as f:f.write(b);f.flush();os.fsync(f.fileno())
    need(pending.read_bytes()==b,"byte readback")
    os.link(pending,dest);pending.unlink()
    fd=os.open(d,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
AG07_EXTRA={"compute-coordinator-20261225/BT-A-019/raw/b500ra-s1.jsonl":"97461f9774b77a224d68eb44189c4bcc89cefdbc61b4471e88d562738c435ff4","compute-coordinator-20261225/BT-A-019/raw/b500ra-s2.jsonl":"cb2897990751d3935fbbbe9ae9428e85ec50987dae66e219bae563cf01269b39","compute-coordinator-20261225/BT-A-019/raw/gen13aff-s1.jsonl":"cfbda099188b5165c8b622d319fc5c32739a7f7cca8ff23d02bbcfd0c3cf5e13","compute-coordinator-20261225/BT-A-019/raw/gen13aff-s2.jsonl":"19b928f9457c6f3251d672b9f887f6b4c87c772e36ef2ae51c43fe948dc78706","compute-coordinator-20261225/BT-A-019/raw/gen13off-s1.jsonl":"40e0d48dd8947961781ba929de570795c9f27e04e82ddf184894c895d65321f8","compute-coordinator-20261225/BT-A-019/raw/gen13off-s2.jsonl":"9c8385465817dcf5a1653516241c15ada984ee7c840140f4db4e5838538f9371","compute-coordinator-20261225/BT-B-002/games.pgn":"59ac48ab944d69fe18c2c7f0b23e891e316143abb6c21204e35f6fee6ef7ae18"}
AG07_WHOLE={"gen17-night/day25-crosscloud/claude-0932/realized40k-ordered.u64":"c87cb585d5ca93acaebe221c995f0b4c292b60f70dac19adf92420da5ae4b273","gen17-night/day25-crosscloud/claude-1114/available-claude-union-v4.u64":"89c3218445ff398a526dcb8aa38709cfde90a5edb4225bc40ac8f3cc36e3f48f","kaggle-partial-holdout/tierA-positions.u64":"aa570a3fcead1bb4e840c22bc51b206ea96760f83a545959d202ddbd9791f1cd","kaggle-partial-holdout/tierB-positions.u64":"0025f1363cdf438bdc59ae8429572ce80eecfb11824d92db676a89f03613bfd8","gen17-night/static-tech-fresh-20261225/full-path-digests.u64":"5aaf9dca2cea2ec742a07c3b606a3ce9b46a4d7a97c0bc8f7a9f09eb27e567a4"}
def refreeze(root,review_path,independent_path,audit_only=False):
    """Must be created/reviewed by AG07 + coordinator, never self-approve."""
    need(review_path is not None and (audit_only or independent_path is not None),"AG07 independent exclusion refreeze receipts mandatory")
    a=json.loads(review_path.read_text());b=json.loads(independent_path.read_text()) if independent_path else None
    need(set(a)=={"schema","source_run","old_E077_status","additional_test_refs","whole_game_u64_refs","historical_unknowns_still_block","reviewed_by"} and a["schema"]=="AG05_AG07_EXCLUSION_REFREEZE_V1" and a["source_run"]==RUN and a["old_E077_status"]=="BLOCK" and a["historical_unknowns_still_block"]is True,"refreeze review schema")
    need(a["additional_test_refs"]==AG07_EXTRA and a["whole_game_u64_refs"]==AG07_WHOLE,"AG07 exact refs incomplete or changed")
    for rel,sh in {**a["additional_test_refs"],**a["whole_game_u64_refs"]}.items():
        p=Path(rel);need(not p.is_absolute()and ".."not in p.parts and re.fullmatch("[0-9a-f]{64}",sh) and (root/p).is_file() and not (root/p).is_symlink() and sha(root/p)==sh,"extra exclusion ref mismatch")
    ret=dict(review=a,review_sha256=sha(review_path))
    if audit_only:return ret
    expected=b.get("exclusion_proof_sha256","")
    need(re.fullmatch("[0-9a-f]{64}",expected) is not None and b=={"schema":"AG07_INDEPENDENT_REFREEZE_RECEIPT_V1","source_run":RUN,"review_sha256":sha(review_path),
       "seven_extra_actual_refs_verified":True,"strict_whole_game_test_and_mixed_claude_verified":True,"old_E077_remains_blocked":True,
       "substantive_independent_review_pass":True,"exclusion_proof_sha256":expected},"independent AG07 receipt mismatch")
    return dict(ret,independent_receipt_sha256=sha(independent_path),expected_proof_sha256=expected)
class PathExclusions:
    def __init__(self,test,hit):self.test=set(test);self.hit=hit
    def __contains__(self,k):return k in self.test or self.hit(k)
def load_exclusions(root,freeze):
    import numpy as np,chess,chess.pgn
    sys.path.insert(0,str(root/"bt-feature-audit/h512-ab-match"))
    from opening_keys import digest
    old=root/"day25-expansion/fresh-pilot";p=old/"OPENINGS-PLAN.json"
    need(sha(p)==PIN_PLAN,"original plan hash");plan=json.loads(p.read_text())
    need(sha(old/"produce.py")==PIN_PRODUCE,"producer source hash")
    refs=dict(PINS);refs.update(plan["known_lists"]);refs.update(plan["prior_source_hashes"]); extra=freeze["review"]["additional_test_refs"];whole=freeze["review"]["whole_game_u64_refs"]
    for k,v in {**extra,**whole}.items():need(k not in refs or refs[k]==v,"extra reference changes existing pin");refs[k]=v
    for sub in ("fresh-pilot","current-wide-v3/real-pilot","current-wide-v3/active-width-lr"):
        d=root/"day25-expansion"/sub
        pp=json.loads((d/("OPENINGS-PLAN.json" if sub=="fresh-pilot" else "WIDTH-OPENINGS-PLAN.json")).read_text())
        for arm,sh in pp["opening_sha256"].items():
            if arm in ("node-screen","time-confirm"): refs[str((d/f"{arm}-openings.jsonl").relative_to(root))]=sh
    # All actual new local PGNs available, pin exact snapshot. Existing original pins never overridden.
    for d in (old,root/"day25-expansion/current-wide-v3/real-pilot",root/"day25-expansion/current-wide-v3/active-width-lr"):
        for p in sorted(d.rglob("*.pgn")):
            need(not p.is_symlink(),"unexpected pgn symlink")
            k=str(p.relative_to(root));refs.setdefault(k,sha(p))
    for p in sorted((root/"day25-expansion/agent01-nnue").rglob("*openings.jsonl")):
        need(not p.is_symlink(),"unexpected prospective panel symlink")
        refs[str(p.relative_to(root))]=sha(p)
    # E077 original source failure retained; exact full paths used EXCLUSIVELY for exclusion.
    previous=root/"day25-expansion/agent05-fresh-source-small"
    er=json.loads((previous/"SOURCE-REPORT.json").read_text())
    need(er["status"]=="SOURCE_GATE_BLOCK" and not er["labels_authorized"] and er["counts"]=={"train":4000,"validation":1000},"E077 original fail must remain")
    efiles=sorted(previous.glob("RAW-*.json"));need(len(efiles)==188,"E077 sealed raw batch count")
    for p in efiles:refs[str(p.relative_to(root))]=sha(p)
    prior=set();test=set();arrays=[];whole_arrays=[];game_count=0;plies=0;old_ids=[]
    for path,sh in sorted(refs.items()):
        f=root/path;need(f.is_file()and not f.is_symlink() and sha(f)==sh,"pinned source mismatch "+path)
        if f.suffix==".u64":
            arr=np.fromfile(f,"<u8");need(len(arr)>0,"empty exclusion file");
            if path in whole or path in extra:whole_arrays.append(arr)
            if path in plan["known_lists"]:arrays.append(arr)
        elif path.startswith("day25-expansion/agent05-fresh-source-small/RAW-"):
            rec=json.loads(f.read_text());raw=rec["stdout_utf8"].encode();need(h(raw)==rec["raw_stdout_sha256"],"E077 raw hash")
            for q in map(json.loads,raw.splitlines()):
                old_ids.append(q["index"]);b=chess.Board()
                for i,u in enumerate(q["moves"],1):
                    b.push_uci(u)
                    if historical_path_in_scope(i):
                        k=digest(b);prior.add(k);test.add(k)
                game_count+=1;plies+=len(q["moves"])
        elif f.suffix==".jsonl":
            for q in readj(f):
                if path in extra:
                    need(type(q.get("pgn")) is list and len(q["pgn"])==2,"A019 PGN list schema")
                    for blob in q["pgn"]:
                        fd=io.StringIO(blob);pg=chess.pgn.read_game(fd);need(pg is not None and not pg.errors and chess.pgn.read_game(fd)is None,"A019 actual PGN parse")
                        b=pg.board();game_count+=1;nonstandard=b.fen()!=chess.STARTING_FEN
                        if nonstandard:test.add(digest(b))
                        for i,m in enumerate(pg.mainline_moves(),1):
                            need(m in b.legal_moves,"A019 actual illegal move");b.push(m);plies+=1
                            if historical_path_in_scope(i,nonstandard):test.add(digest(b))
                for k in ("network_symmetry_sha256","canonical_sha256"):
                    if k in q:
                        prior.add(q[k]);
                        if path in extra:test.add(q[k])
                if "suffix_keys" in q:test.update(q["suffix_keys"])
                if f.name=="COMPLETE-GAMES.jsonl":
                    b=chess.Board()
                    for i,u in enumerate(q["moves"],1):
                        b.push_uci(u)
                        if i>=10:prior.add(digest(b))
                    game_count+=1;plies+=len(q["moves"])
        elif f.suffix==".pgn":
            with f.open()as fd:
                while True:
                    pg=chess.pgn.read_game(fd)
                    if pg is None:break
                    need(not pg.errors,"invalid actual PGN");b=pg.board();game_count+=1;nonstandard=b.fen()!=chess.STARTING_FEN
                    if nonstandard:test.add(digest(b))
                    for i,m in enumerate(pg.mainline_moves(),1):
                        need(m in b.legal_moves,"illegal old game");b.push(m);plies+=1
                        if historical_path_in_scope(i,nonstandard):test.add(digest(b))
        elif f.suffix==".tsv":
            for l in f.open():
                try:
                    k=digest(chess.Board(l.split("\t")[0]));prior.add(k)
                    if path in extra:test.add(k)
                except ValueError:pass
    need(old_ids==list(range(2600250000,2600256000)),"E077 historical seed IDs mismatch")
    union=np.unique(np.concatenate(arrays))
    need(len(union)==plan["known_digest_union_keys"],"known union mismatch");need(whole_arrays,"whole-game mixed/test u64 absent");whole_union=np.unique(np.concatenate(whole_arrays))
    def path_hit(k):
        v=np.uint64(int.from_bytes(bytes.fromhex(k)[:8],"little"));i=np.searchsorted(whole_union,v);return i<len(whole_union) and whole_union[i]==v
    def known(k):
        v=np.uint64(int.from_bytes(bytes.fromhex(k)[:8],"little"));i=np.searchsorted(union,v)
        return k in prior or k in test or path_hit(k) or (i<len(union)and union[i]==v)
    return digest,known,test,path_hit,dict(refs=refs,refreeze_review_sha256=freeze["review_sha256"],prior_keys_sha256=h(canon(sorted(prior))),test_keys_sha256=h(canon(sorted(test))),whole_game_u64_count=len(whole_union),whole_game_u64_sha256=h(whole_union.astype("<u8").tobytes()),known_union=len(union),known_union_sha256=h(union.astype("<u8").tobytes()),
        prior_keys=len(prior),test_keys=len(test),replayed_games=game_count,replayed_plies=plies,
        missing=plan["missing"],e075_prospective_materialized=any("agent01-nnue" in k for k in refs),E077_original_gate="BLOCK_RETAINED",E077_exclusion_games=len(old_ids))
def book(root):
    t=ast.parse((root/"day25-expansion/fresh-pilot/produce.py").read_text())
    for n in t.body:
        if isinstance(n,ast.Assign)and any(isinstance(v,ast.Name)and v.id=="book"for v in n.targets):return ast.literal_eval(n.value)
    raise ValueError("book not found")
def opening(seed,fam,digest,excluded,seen,suffix=False):
    import chess
    rng=random.Random(seed)
    for _ in range(500):
        b=chess.Board();moves=[];keys=[]
        for san in fam.split():
            m=b.parse_san(san);b.push(m);moves.append(m.uci())
        while len(moves)<12:
            pool=sorted(b.legal_moves,key=lambda m:m.uci())
            if not pool:break
            good=[m for m in pool if not b.gives_check(m) and not b.is_capture(m) and b.piece_type_at(m.from_square)in(chess.PAWN,chess.KNIGHT,chess.BISHOP)]
            m=rng.choice(good or pool);b.push(m);moves.append(m.uci())
            if len(moves)>=10:keys.append(digest(b))
        if len(moves)!=12 or b.is_check()or b.is_game_over():continue
        check=keys if suffix else keys[-1:]
        if len(set(check))!=len(check) or any(excluded(k) or k in seen for k in check):continue
        seen.update(check);return dict(moves_uci=moves,suffix_keys=keys,fen=b.fen(en_passant="fen"),opening_key=keys[-1],family=fam)
    raise ValueError("opening exhaustion")
def state(b,digest):
    import chess
    pc=len(b.piece_map());legal=list(b.legal_moves);force=sum(b.is_capture(m)or b.gives_check(m)or bool(m.promotion) for m in legal)
    passed=False
    for color in (True,False):
        for sq in b.pieces(chess.PAWN,color):
            file=chess.square_file(sq);rank=chess.square_rank(sq)
            if not any(abs(chess.square_file(e)-file)<=1 and (chess.square_rank(e)>rank if color else chess.square_rank(e)<rank) for e in b.pieces(chess.PAWN,not color)):passed=True
    return dict(passed_pawn=passed,fen=b.fen(en_passant="fen"),canonical_sha256=digest(b),phase="endgame"if pc<=12 else "middlegame"if pc<=24 else "opening",
        stm="white"if b.turn else "black",legal_ep=b.has_legal_en_passant(),repetition2=b.is_repetition(2),halfmove50=b.halfmove_clock>=50,
        promo=any(m.promotion for m in legal),forcing2=force>=2,pawnonly=all(p.piece_type in (chess.KING,chess.PAWN)for p in b.piece_map().values()),
        reciprocal_rook=bool(b.pieces(chess.ROOK,True)and b.pieces(chess.ROOK,False)))
def replay(q,opening_moves,digest,known,holdout):
    import chess
    i=q["index"];s=q["stats"];need(q["moves"][:12]==opening_moves and not q["samples"] and s["nodes_sampled"]==s["searches_sampled"]==0 and s["nodes_are_real"] is True,"source parity")
    need(0<=s["nodes_fast"]<=2500*s["searches_fast"],"node budget")
    b=chess.Board();positions=[];hit=False
    for ply,u in enumerate(q["moves"],1):
        need(not b.is_game_over(claim_draw=False),"continued after terminal")
        b.push_uci(u)
        if ply>=10 and digest(b) in holdout:hit=True
        if ply>=16 and ply<len(q["moves"]) and (ply-16)%3==0 and not b.is_check() and not b.is_game_over()and not b.is_repetition(3):
            k=digest(b)
            if not known(k) and k not in holdout:
                st=state(b,digest);st.update(index=i,ply=ply,split=split(i),history_sha256=h(canon(q["moves"][:ply])),game_sha256=h(canon(q)))
                st["id"]=h(canon([st["game_sha256"],ply,k]));positions.append(st)
    if q["over"]=="opening_rejected":
        need(not s["scout_accepted"] and s["nodes_fast"]==0,"invalid rejected game");return "opening_rejected",[]
    need(s["scout_accepted"] and s["nodes_scout"]==20000 and abs(s["scout_cp"])<=100,"scout contract")
    result=b.result(claim_draw=False)
    if result=="*" and (b.is_repetition(3) or b.is_fifty_moves()):result="1/2-1/2"
    need((result=="*")== (q["over"]=="ply-limit") and q["over"]not in ("threefold-next","50claim"),"termination mismatch")
    return ("censored",[])if result=="*" else ("test_overlap",[])if hit else ("complete",positions)
MINIMA={"legal_ep":.002,"repetition2":.02,"halfmove50":.03,"promo":.03,"forcing2":.50,"pawnonly":.01,"reciprocal_rook":.05,"passed_pawn":.20}
def source_supply(pool):
    # Deterministic canonical ownership before selection, no scores or test outcomes.
    grouped={};ids=set();game_splits={}
    for cell,items in pool.items():
        for r in items:
            need(set(r)=={"fen","canonical_sha256","phase","stm","legal_ep","repetition2","halfmove50","promo","forcing2","pawnonly","reciprocal_rook","passed_pawn","index","ply","split","history_sha256","game_sha256","id"},"unexpected or label fields")
            need(cell==(r["split"],r["phase"],r["stm"]) and r["split"]==split(r["index"]) and r["id"]not in ids and game_splits.setdefault(r["index"],r["split"])==r["split"],"source row ID/split/cell mismatch");ids.add(r["id"])
            need(all(type(r[k])is bool for k in MINIMA),"nonboolean source feature")
            k=r["canonical_sha256"];grouped.setdefault(k,set()).add(r["split"])
    owner={k:sorted(v)[int(h(canon([RUN,k]))[:8],16)%len(v)]for k,v in grouped.items()}
    owned=collections.defaultdict(list);report={}
    for cell in [(sp,ph,stm)for sp in ("train","validation")for ph in ("opening","middlegame","endgame")for stm in ("white","black")]:
        rs=pool.get(cell,[]);q=[r for r in rs if owner[r["canonical_sha256"]]==r["split"]]
        owned[cell]=q
        report["|".join(cell)]={k:{"rows":sum(1 for r in q if r[k]),"canonical":len({r["canonical_sha256"]for r in q if r[k]}),
          "games":len({r["index"]for r in q if r[k]})}for k in MINIMA}
        report["|".join(cell)]["all"]={"rows":len(q),"canonical":len({r["canonical_sha256"]for r in q}),"games":len({r["index"]for r in q})}
    necessary_shortfalls={}
    for sp,goal in (("train",TRAIN),("validation",DEV)):
        allrows=[r for c,rs in owned.items()if c[0]==sp for r in rs]
        for k,v in MINIMA.items():
            supply=len({r["canonical_sha256"]for r in allrows if r[k]});minimum=math.ceil(goal*v)
            if supply<minimum:necessary_shortfalls[sp+":"+k]=minimum-supply
    return owned,dict(scope="ACTUAL_ELIGIBLE_PRESELECTION_CANONICAL_GAME_SUPPLY_BEFORE_CAP_SPACING",necessary_canonical_shortfalls=necessary_shortfalls,canonical_groups=len(grouped),
      cross_split_groups=sum(len(v)>1 for v in grouped.values()),cells=report,ownership="hash(RUN,canonical) among observed candidate splits before selection")
def select(pool):
    """Rare-first prospective V2 lazy deterministic queues. No label fields and no test tuning."""
    import fractions
    out=[];used=set();plies=collections.defaultdict(list);counts=collections.Counter();targeted={};details={}
    for sp,goal in (("train",TRAIN),("validation",DEV)):
        cells={(sp,ph,stm):goal//(4 if ph=="middlegame" else 8)for ph in ("opening","middlegame","endgame")for stm in ("white","black")}
        candidates=sorted([r for c in cells for r in pool.get(c,[])],key=lambda r:h(canon([RUN,r["id"]])))
        minima={k:math.ceil(goal*v)for k,v in MINIMA.items()};feat=collections.Counter()
        queues={k:iter([r for r in candidates if r[k]])for k in MINIMA}
        supply={k:len({r["canonical_sha256"]for r in candidates if r[k]})for k in MINIMA}
        def eligible(r):
            c=(sp,r["phase"],r["stm"]);i=r["index"];v=r["ply"]
            return counts[c]<cells[c] and r["canonical_sha256"]not in used and len(plies[i])<4 and all(abs(v-a)>=12 for a in plies[i])
        def pick(r):
            c=(sp,r["phase"],r["stm"]);out.append(r);counts[c]+=1;used.add(r["canonical_sha256"]);plies[r["index"]].append(r["ply"])
            feat.update(k for k in MINIMA if r[k])
        n=0
        # Scarcity based on frozen exact eligible canonical supply / unmet quota.
        # Each queue traversed at most once; eligibility can only monotonically decrease.
        while n<goal//4:
            keys=[k for k in queues if feat[k]<minima[k]]
            if not keys:break
            k=min(keys,key=lambda k:(fractions.Fraction(supply[k],minima[k]-feat[k]),k))
            for r in queues[k]:
                if eligible(r):pick(r);n+=1;break
            else:del queues[k]
        targeted[sp]=n
        for r in candidates:
            if eligible(r):pick(r)
        actual=sum(counts[c]for c in cells);details[sp]={"targeted":n,"representative":actual-n,
            "supply":supply,"short_cells":{"|".join(c):v-counts[c]for c,v in cells.items()if counts[c]!=v},
            "quota_shortfalls":{k:minima[k]-feat[k]for k in MINIMA if feat[k]<minima[k]}}
    return out,{"|".join(k):v for k,v in counts.items()},details
def quality(rows):
    c=collections.Counter(r["split"] for r in rows);stats={}
    for sp,n in (("train",TRAIN),("validation",DEV)):
        a=[r for r in rows if r["split"]==sp];stats[sp]={k:sum(r[k] for r in a) for k in ("legal_ep","repetition2","halfmove50","promo","forcing2","pawnonly","reciprocal_rook","passed_pawn")}
    # Provisional quotas, never retroactively relax to claim a pass. No labels even on pass.
    minima={"legal_ep":.002,"repetition2":.02,"halfmove50":.03,"promo":.03,"forcing2":.50,"pawnonly":.01,"reciprocal_rook":.05,"passed_pawn":.20}
    bad=[f"{sp}:{k}"for sp,n in (("train",TRAIN),("validation",DEV))for k,v in minima.items()if stats[sp][k]<math.ceil(n*v)]
    return dict(counts=dict(c),stats=stats,quota_minima=minima,failed_quotas=bad,source_count_pass=c["train"]==TRAIN and c["validation"]==DEV,
                status="SOURCE_GATE_REVIEW_PENDING" if not bad and c["train"]==TRAIN and c["validation"]==DEV else "SOURCE_GATE_BLOCK",
                training_authorized=False,labels_authorized=False)
def execute(root,out,lease,freeze):
    need(lease and preflight(out.parent,initial=True)["ok"],"fresh lease/storage required")
    digest,known,old_test,path_hit,proof=load_exclusions(root,freeze)
    need(h(canon(proof))==freeze["expected_proof_sha256"],"independent exclusion proof refreeze mismatch")
    need(preflight(out.parent,initial=True)["ok"],"disk changed during exclusion audit")
    out.mkdir(mode=0o700,parents=False,exist_ok=False)
    fam=book(root);seen=set();hold=[]
    for arm,n in (("node",128),("time",256)):
        for j in range(n):
            hold.append(dict(opening(SEED-10000+len(hold),fam[j%len(fam)],digest,known,seen,True),arm=arm,index=j))
    write_new(out,"HOLDOUT.jsonl",jl(hold));holdout=PathExclusions(set(seen)|old_test,path_hit)
    contract=dict(run=RUN,lease=lease,owner_authorization="#8073358449 fresh-only",seed=SEED,attempts=ATTEMPTS,train=TRAIN,dev=DEV,
        holdout_sha256=sha(out/"HOLDOUT.jsonl"),exclusions=proof,source_only=True,training_authorized=False,labels_authorized=False,
        historical_clearance=False,pins=PINS,source_sha256=PIN_PRODUCE,self_sha256=sha(Path(__file__)),independent_refreeze_receipt_sha256=freeze["independent_receipt_sha256"],exclusion_proof_sha256=h(canon(proof)),selection_prereg="rare-first-v2 lazy queues: exact eligible conditional canonical ownership, <=25% target, >=75% representative on full pass, same strict quotas, no fallback")
    write_new(out,"CONTRACT.json",canon(contract)+b"\n")
    # Freeze all source openings before selfplay, independent of opening-scout result.
    jobs=[];seen=set()
    for i in range(SEED,SEED+ATTEMPTS):
        op=opening(i,fam[(i-SEED)%len(fam)],digest,lambda k:known(k)or k in holdout,seen,True)
        jobs.append(dict(index=i,moves_uci=op["moves_uci"],opening_key=op["opening_key"],suffix_keys=op["suffix_keys"]))
    write_new(out,"JOBS.jsonl",jl(jobs))
    cmd=[str(root/"gen17-night/selfplay_equalgame_scout_realized_noteacher"),"--eval-file",str(root/"gen17-recovery/gen13-c0.bnn"),"--hash","16","--nodes","20000","--fast-nodes","2500","--random-plies","12","--max-plies","300","--sample-every","5"]
    counts=collections.Counter();pool=collections.defaultdict(list);t=time.monotonic();node_total=0
    for b in range(0,len(jobs),BATCH):
        need(time.monotonic()-t<3600,"wall hard stop")
        used=sum(p.stat().st_size for p in out.iterdir()if p.is_file())
        need(preflight(out,used,2**20)["ok"],"disk hard stop before game batch")
        subset=jobs[b:b+BATCH];inp="".join(str(j["index"])+" "+" ".join(j["moves_uci"])+"\n"for j in subset).encode()
        r=subprocess.run(cmd,input=inp,capture_output=True,timeout=90,env={**os.environ,"OMP_NUM_THREADS":"1"})
        need(r.returncode==0 and len(r.stdout)<=2**20 and len(r.stderr)<=65536,"source process failure")
        raw=[json.loads(l)for l in r.stdout.splitlines()]
        need([q["index"]for q in raw]==[j["index"]for j in subset],"source IDs/order mismatch")
        rec=dict(batch=b,cmd=cmd,input_sha256=h(inp),raw_stdout_sha256=h(r.stdout),stderr_sha256=h(r.stderr),stdout_utf8=r.stdout.decode("utf-8"),stderr_utf8=r.stderr.decode("utf-8"),
            source_binary_sha256=PINS["gen17-night/selfplay_equalgame_scout_realized_noteacher"],exit=r.returncode)
        write_new(out,f"RAW-{b:06d}.json",canon(rec)+b"\n")
        for q,j in zip(raw,subset):
            st,rs=replay(q,j["moves_uci"],digest,known,holdout);counts[st]+=1;node_total+=q["stats"]["nodes_fast"]+q["stats"]["nodes_scout"];need(node_total<=ATTEMPTS*(300*2500+20000),"total node hard cap")
            for row in rs:pool[row["split"],row["phase"],row["stm"]].append(row)
        if b%320==0:print("source attempts",b+len(subset),"counts",dict(counts),flush=True)
    owned,supply=source_supply(pool);write_new(out,"PRESELECTION-SUPPLY.json",canon(supply)+b"\n");rows,cells,selection=select(owned);write_new(out,"FROZEN-SOURCE-ROWS.jsonl",jl(rows))
    report=dict(quality(rows),run=RUN,cells=cells,selection=selection,supply_sha256=sha(out/"PRESELECTION-SUPPLY.json"),game_counts=dict(counts),actual_nodes=node_total,elapsed_s=time.monotonic()-t,
        source_rows_sha256=sha(out/"FROZEN-SOURCE-ROWS.jsonl"),contract_sha256=sha(out/"CONTRACT.json"))
    write_new(out,"SOURCE-REPORT.json",canon(report)+b"\n");print(json.dumps(report,sort_keys=True),flush=True)
def verify(root,out,freeze):
    """Independent read-only source audit. Recompute legal history/selected rows; no launch."""
    import chess
    digest,known,old_test,path_hit,proof=load_exclusions(root,freeze)
    c=json.loads((out/"CONTRACT.json").read_text())
    need(c["exclusions"]==proof and c["run"]==RUN and c["seed"]==SEED and c["source_only"] and not c["training_authorized"] and not c["labels_authorized"],"contract/exclusion mismatch")
    need(c["self_sha256"]==sha(Path(__file__)) and c["holdout_sha256"]==sha(out/"HOLDOUT.jsonl"),"contract hash mismatch")
    panel=list(readj(out/"HOLDOUT.jsonl"));seen=set()
    need(len(panel)==384 and collections.Counter(r["arm"]for r in panel)=={"node":128,"time":256},"holdout count")
    for r in panel:
        b=chess.Board();ks=[]
        for i,u in enumerate(r["moves_uci"],1):
            b.push_uci(u)
            if i>=10:ks.append(digest(b))
        need(i==12 and ks==r["suffix_keys"] and r["opening_key"]==ks[-1] and r["fen"]==b.fen(en_passant="fen"),"holdout state mismatch")
        need(not any(k in seen or known(k) for k in ks),"holdout overlap");seen.update(ks)
    holdout=PathExclusions(seen|old_test,path_hit);jobs=list(readj(out/"JOBS.jsonl"))
    need([r["index"]for r in jobs]==list(range(SEED,SEED+ATTEMPTS)),"jobs ID mismatch")
    seen_jobs=set()
    for r in jobs:
        b=chess.Board();ks=[]
        for i,u in enumerate(r["moves_uci"],1):
            b.push_uci(u)
            if i>=10:ks.append(digest(b))
        need(i==12 and ks==r["suffix_keys"] and r["opening_key"]==ks[-1] and len(set(ks))==3 and not any(k in seen_jobs or k in holdout or known(k) for k in ks),"source job suffix overlap or state mismatch");seen_jobs.update(ks)
    pool=collections.defaultdict(list);counts=collections.Counter();nodes=0
    need(not any(p.name.startswith(".pending-")for p in out.iterdir()),"pending partial source")
    need(len(list(out.glob("RAW-*.json")))==math.ceil(ATTEMPTS/BATCH),"partial batch set")
    for b in range(0,len(jobs),BATCH):
        rec=json.loads((out/f"RAW-{b:06d}.json").read_text());subset=jobs[b:b+BATCH]
        inp="".join(str(j["index"])+" "+" ".join(j["moves_uci"])+"\n"for j in subset).encode()
        raw=rec["stdout_utf8"].encode();stderr=rec["stderr_utf8"].encode()
        need(rec["batch"]==b and rec["exit"]==0 and rec["input_sha256"]==h(inp) and rec["raw_stdout_sha256"]==h(raw) and rec["stderr_sha256"]==h(stderr),"raw receipt mismatch")
        rs=[json.loads(l)for l in raw.splitlines()];need([q["index"]for q in rs]==[j["index"]for j in subset],"raw ordering")
        for q,j in zip(rs,subset):
            st,rr=replay(q,j["moves_uci"],digest,known,holdout);counts[st]+=1;nodes+=q["stats"]["nodes_fast"]+q["stats"]["nodes_scout"]
            for row in rr:pool[row["split"],row["phase"],row["stm"]].append(row)
    owned,supply=source_supply(pool);need(canon(supply)+b"\n"==(out/"PRESELECTION-SUPPLY.json").read_bytes(),"supply replay mismatch");rows,cells,selection=select(owned);need(jl(rows)==(out/"FROZEN-SOURCE-ROWS.jsonl").read_bytes(),"selected rows independent replay mismatch")
    actual=quality(rows);expected=json.loads((out/"SOURCE-REPORT.json").read_text())
    need(all(expected[k]==v for k,v in actual.items())and expected["actual_nodes"]==nodes and expected["game_counts"]==dict(counts)and expected["cells"]==cells and expected["selection"]==selection and expected["supply_sha256"]==sha(out/"PRESELECTION-SUPPLY.json"),"source quality report mismatch")
    return dict(actual,independent_replay=True,rows=len(rows),actual_nodes=nodes,source_rows_sha256=sha(out/"FROZEN-SOURCE-ROWS.jsonl"))
def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);p.add_argument("--out",type=Path);p.add_argument("--lease");p.add_argument("--execute",action="store_true");p.add_argument("--verify",action="store_true");p.add_argument("--audit-exclusions",action="store_true");p.add_argument("--exclusion-review",type=Path);p.add_argument("--independent-refreeze",type=Path);a=p.parse_args()
    root=a.root.resolve(strict=True)
    if a.audit_exclusions:
        need(not a.execute and not a.verify,"audit only");freeze=refreeze(root,a.exclusion_review,None,True);_,_,_,_,proof=load_exclusions(root,freeze);print(json.dumps({"exclusion_proof_sha256":h(canon(proof)),"proof":proof,"generation_authorized":False},sort_keys=True));return
    if a.verify:
        need(not a.execute and a.out is not None,"verify only");print(json.dumps(verify(root,a.out,refreeze(root,a.exclusion_review,a.independent_refreeze)),sort_keys=True));return
    if not a.execute:
        print(json.dumps(preflight(root,initial=True),sort_keys=True));return
    need(a.out is not None and a.out.parent.resolve(strict=True)==root/"day25-expansion","isolated day25-expansion output required")
    need(a.out.name=="agent05-rare-fresh-source-v2","explicit fresh output name")
    execute(root,a.out,a.lease,refreeze(root,a.exclusion_review,a.independent_refreeze))
if __name__=="__main__":main()
